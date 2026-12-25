import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import audit, member_ctx, require_role
from app.db import get_db
from app.models import Incident, MaintenanceWindow, Service, StatusPage
from app.schemas import MaintenanceIn, StatusPageIn, iso

log = logging.getLogger(__name__)

router=APIRouter(prefix="/workspaces/{wid}/status-pages", tags=["status-pages"])
@router.get("")
def list_sp(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return [{"id":str(s.id),"slug":s.slug,"title":s.title,"service_ids":s.service_ids or [],"created_at":iso(s.created_at)} for s in db.query(StatusPage).filter_by(workspace_id=wid).all()]
@router.post("", status_code=201)
def create_sp(wid: uuid.UUID, data: StatusPageIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    if db.query(StatusPage).filter_by(slug=data.slug).first(): raise HTTPException(400,"Slug already exists")
    for sid in (data.service_ids or []):
        try: ok=db.query(Service).filter_by(id=uuid.UUID(sid), workspace_id=wid).first()
        except ValueError: ok=None
        if not ok: raise HTTPException(400,"service_ids must belong to this workspace")
    s=StatusPage(workspace_id=wid, slug=data.slug, title=data.title, service_ids=data.service_ids); db.add(s); audit(db, wid, user.id, "status_page.create", str(s.id)); db.commit(); db.refresh(s)
    return {"id":str(s.id),"slug":s.slug,"title":s.title,"service_ids":s.service_ids,"created_at":iso(s.created_at)}
@router.patch("/{pid}")
def patch_sp(wid: uuid.UUID, pid: uuid.UUID, data: dict, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; s=db.query(StatusPage).filter_by(id=pid, workspace_id=wid).first()
    if not s: raise HTTPException(404,"Status page not found")
    for k,v in data.items():
        if k in ("slug","title","service_ids"): setattr(s,k,v)
    db.commit(); return {"id":str(s.id),"slug":s.slug,"title":s.title,"service_ids":s.service_ids}
@router.post("/{pid}/maintenance")
def create_maint(wid: uuid.UUID, pid: uuid.UUID, data: MaintenanceIn, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; s=db.query(StatusPage).filter_by(id=pid, workspace_id=wid).first()
    if not s: raise HTTPException(404,"Status page not found")
    mw=MaintenanceWindow(status_page_id=pid, workspace_id=wid, title=data.title, message=data.message, starts_at=data.starts_at, ends_at=data.ends_at)
    db.add(mw); db.commit(); db.refresh(mw); return {"id":str(mw.id),"title":mw.title,"message":mw.message,"starts_at":iso(mw.starts_at),"ends_at":iso(mw.ends_at)}
@router.get("/{pid}/maintenance")
def list_maint(wid: uuid.UUID, pid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return [{"id":str(x.id),"title":x.title,"message":x.message,"starts_at":iso(x.starts_at),"ends_at":iso(x.ends_at)} for x in db.query(MaintenanceWindow).filter_by(status_page_id=pid, workspace_id=wid).all()]

public_router=APIRouter(tags=["public-status"])
@public_router.get("/public/status/{slug}")
def public_status(slug: str, db: Session=Depends(get_db)):
    sp=db.query(StatusPage).filter_by(slug=slug).first()
    if not sp: raise HTTPException(404,"Status page not found")
    svcs=[]; overall="operational"
    for sid in (sp.service_ids or []):
        try: s=db.query(Service).filter_by(id=uuid.UUID(sid), workspace_id=sp.workspace_id).first()
        except Exception as e:  # noqa: BLE001 - one bad service id must not break the public status page
            # Skip service ids that are not valid UUIDs; the page still renders the rest.
            log.debug("skipping invalid service id %s: %s", sid, e)
            continue
        if not s: continue
        # uptime 30d
        from datetime import timedelta
        since=datetime.now(UTC)-timedelta(days=30)
        from app.models import HealthCheck
        checks=db.query(HealthCheck).filter(HealthCheck.service_id==s.id, HealthCheck.checked_at>=since).all()
        up=(sum(1 for c in checks if c.status=="up")/len(checks)*100) if checks else None
        svcs.append({"name":s.name,"status":s.status,"uptime_30d":up})
        if s.status=="down": overall="major_outage"
        elif s.status=="degraded" and overall=="operational": overall="degraded"
    now=datetime.now(UTC)
    maint=[{"title":x.title,"message":x.message,"starts_at":iso(x.starts_at),"ends_at":iso(x.ends_at)} for x in db.query(MaintenanceWindow).filter_by(status_page_id=sp.id).all()]
    if any(x.starts_at<=now<=x.ends_at for x in db.query(MaintenanceWindow).filter_by(status_page_id=sp.id).all()): overall="maintenance"
    incs=[{"title":i.title,"severity":i.severity,"status":i.status,"detected_at":iso(i.detected_at)} for i in db.query(Incident).filter(Incident.workspace_id==sp.workspace_id, Incident.status.in_(["detected","acknowledged","investigating"])).order_by(Incident.detected_at.desc()).limit(10).all()]
    return {"title":sp.title,"overall":overall,"services":svcs,"incidents":incs,"maintenance":maint,"updated_at":now.isoformat().replace("+00:00","Z")}
