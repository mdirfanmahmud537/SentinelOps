import logging
import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.core.deps import audit, ensure_aware, member_ctx, require_role
from app.db import get_db
from app.core.config import settings
from app.core.rate_limit import check_rate, client_ip
from app.models import HealthCheck, Incident, MaintenanceWindow, Service, StatusPage
from app.schemas import MaintenanceIn, StatusPageIn, iso

log = logging.getLogger(__name__)

router=APIRouter(prefix="/workspaces/{wid}/status-pages", tags=["status-pages"])
_SLUG_RE=re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
def _validate_slug_service_ids(db, wid, slug, service_ids, exclude_id=None):
    if slug is not None:
        if not _SLUG_RE.match(slug): raise HTTPException(400,"Slug must be lowercase letters, digits, '-' or '_'")
        q=db.query(StatusPage).filter_by(slug=slug)
        if exclude_id is not None: q=q.filter(StatusPage.id!=exclude_id)
        if q.first(): raise HTTPException(400,"Slug already exists")
    for sid in (service_ids or []):
        try: ok=db.query(Service).filter_by(id=uuid.UUID(str(sid)), workspace_id=wid).first()
        except ValueError: ok=None
        if not ok: raise HTTPException(400,"service_ids must belong to this workspace")
@router.get("")
def list_sp(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return [{"id":str(s.id),"slug":s.slug,"title":s.title,"service_ids":s.service_ids or [],"created_at":iso(s.created_at)} for s in db.query(StatusPage).filter_by(workspace_id=wid).all()]
@router.post("", status_code=201)
def create_sp(wid: uuid.UUID, data: StatusPageIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    _validate_slug_service_ids(db, wid, data.slug, data.service_ids)
    s=StatusPage(workspace_id=wid, slug=data.slug, title=data.title, service_ids=data.service_ids); db.add(s); audit(db, wid, user.id, "status_page.create", str(s.id)); db.commit(); db.refresh(s)
    return {"id":str(s.id),"slug":s.slug,"title":s.title,"service_ids":s.service_ids,"created_at":iso(s.created_at)}
@router.patch("/{pid}")
def patch_sp(wid: uuid.UUID, pid: uuid.UUID, data: dict, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; s=db.query(StatusPage).filter_by(id=pid, workspace_id=wid).first()
    if not s: raise HTTPException(404,"Status page not found")
    # Patch skipped the create-time checks: slug collisions 500'd on the
    # unique index and foreign service_ids could be attached.
    _validate_slug_service_ids(db, wid, data.get("slug"), data.get("service_ids"), exclude_id=pid)
    for k,v in data.items():
        if k in ("slug","title","service_ids"): setattr(s,k,v)
    db.commit(); return {"id":str(s.id),"slug":s.slug,"title":s.title,"service_ids":s.service_ids}
@router.post("/{pid}/maintenance")
def create_maint(wid: uuid.UUID, pid: uuid.UUID, data: MaintenanceIn, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; s=db.query(StatusPage).filter_by(id=pid, workspace_id=wid).first()
    if not s: raise HTTPException(404,"Status page not found")
    if data.ends_at<=data.starts_at: raise HTTPException(400,"ends_at must be after starts_at")
    mw=MaintenanceWindow(status_page_id=pid, workspace_id=wid, title=data.title, message=data.message, starts_at=data.starts_at, ends_at=data.ends_at)
    db.add(mw); db.commit(); db.refresh(mw); return {"id":str(mw.id),"title":mw.title,"message":mw.message,"starts_at":iso(mw.starts_at),"ends_at":iso(mw.ends_at)}
@router.get("/{pid}/maintenance")
def list_maint(wid: uuid.UUID, pid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return [{"id":str(x.id),"title":x.title,"message":x.message,"starts_at":iso(x.starts_at),"ends_at":iso(x.ends_at)} for x in db.query(MaintenanceWindow).filter_by(status_page_id=pid, workspace_id=wid).all()]

public_router=APIRouter(tags=["public-status"])
@public_router.get("/public/status/{slug}")
def public_status(slug: str, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"public-status:{client_ip(request)}:{slug}", 60, 60)
    sp=db.query(StatusPage).filter_by(slug=slug).first()
    if not sp: raise HTTPException(404,"Status page not found")
    svcs=[]; overall="operational"
    _ids=[]
    for sid in (sp.service_ids or []):
        try: _ids.append(uuid.UUID(str(sid)))
        except ValueError: pass
    from datetime import timedelta as _td
    _since=datetime.now(UTC)-_td(days=30)
    _agg={}
    if _ids:
        for _sid,_total,_up in db.query(HealthCheck.service_id, func.count(HealthCheck.id), func.sum(case((HealthCheck.status=="up",1),else_=0))).filter(HealthCheck.service_id.in_(_ids), HealthCheck.checked_at>=_since).group_by(HealthCheck.service_id).all():
            _agg[_sid]=((_up or 0)/_total*100) if _total else None
    for sid in (sp.service_ids or []):
        try: s=db.query(Service).filter_by(id=uuid.UUID(sid), workspace_id=sp.workspace_id).first()
        except Exception as e:  # noqa: BLE001 - one bad service id must not break the public status page
            # Skip service ids that are not valid UUIDs; the page still renders the rest.
            log.debug("skipping invalid service id %s: %s", sid, e)
            continue
        if not s: continue
        up=_agg.get(s.id)
        svcs.append({"name":s.name,"status":s.status,"uptime_30d":up})
        if s.status=="down": overall="major_outage"
        elif s.status=="degraded" and overall=="operational": overall="degraded"
    now=datetime.now(UTC)
    windows=db.query(MaintenanceWindow).filter_by(status_page_id=sp.id).order_by(MaintenanceWindow.starts_at.desc()).limit(20).all()
    maint=[{"title":x.title,"message":x.message,"starts_at":iso(x.starts_at),"ends_at":iso(x.ends_at)} for x in windows]
    if any(ensure_aware(x.starts_at)<=now<=ensure_aware(x.ends_at) for x in windows): overall="maintenance"
    # Only incidents for services actually on this page: previously every
    # open incident in the workspace (incl. private services) was public.
    page_service_ids=[]
    for sid in (sp.service_ids or []):
        try: page_service_ids.append(uuid.UUID(str(sid)))
        except ValueError: pass
    incs=[]
    if page_service_ids:
        incs=[{"title":i.title,"severity":i.severity,"status":i.status,"detected_at":iso(i.detected_at)} for i in db.query(Incident).filter(Incident.workspace_id==sp.workspace_id, Incident.service_id.in_(page_service_ids), Incident.status.in_(["detected","acknowledged","investigating"])).order_by(Incident.detected_at.desc()).limit(10).all()]
    return {"title":sp.title,"overall":overall,"services":svcs,"incidents":incs,"maintenance":maint,"updated_at":now.isoformat().replace("+00:00","Z")}
