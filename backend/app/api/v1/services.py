import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.deps import audit, member_ctx, paginate, require_role
from app.core.rate_limit import check_rate
from app.core.encryption import encrypt_dict, encrypt_str
from app.models import HealthCheck, Service
from app.monitoring.checker import run_check
from app.schemas import ServiceIn, ServicePatch, iso
from app.services.common import check_out, service_out
from app.services.ssrf import validate_host, validate_url

router=APIRouter(prefix="/workspaces/{wid}/services", tags=["services"])
def _get_service(db, wid, sid):
    s=db.query(Service).filter_by(id=sid, workspace_id=wid).first()
    if not s: raise HTTPException(404,"Service not found")
    return s
def _validate_create(data, role):
    if data.type not in ("website","api","tcp","dns"): raise HTTPException(400,"Invalid type")
    if getattr(data, "allow_private", False) and role not in ("admin","owner"):
        raise HTTPException(403,"allow_private requires admin+")
    ap = bool(getattr(data, "allow_private", False))
    if data.type in ("website","api"):
        if not data.url: raise HTTPException(400,"url required")
        validate_url(data.url, ap)
    if data.type in ("tcp","dns"):
        if not data.host: raise HTTPException(400,"host required")
        validate_host(data.host, ap)
    if data.method and data.method.upper() in ("POST","PUT","PATCH","DELETE"):
        if data.type!="api": raise HTTPException(400,"Write methods only for api services")
        if not data.allow_write_methods: raise HTTPException(400,"allow_write_methods=true required for destructive methods")
        if role not in ("admin","owner"): raise HTTPException(403,"Destructive methods require admin+")
    if data.method and data.method.upper() not in ("GET","HEAD","POST","PUT","PATCH","DELETE"): raise HTTPException(400,"Invalid method")
@router.get("")
def list_services(wid: uuid.UUID, type: str=Query(None), status: str=Query(None), search: str=Query(None), page: int=1, page_size: int=20, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; q=db.query(Service).filter_by(workspace_id=wid)
    if type: q=q.filter_by(type=type)
    if status: q=q.filter_by(status=status)
    if search: q=q.filter(Service.name.ilike(f"%{search}%"))
    q=q.order_by(Service.created_at.desc())
    r=paginate(q, page, page_size); r["items"]=[service_out(s) for s in r["items"]]; return r
@router.post("", status_code=201)
def create_service(wid: uuid.UUID, data: ServiceIn, ctx=Depends(require_role("engineer"))):
    user,m,db=ctx; _validate_create(data, m.role)
    s=Service(workspace_id=wid, name=data.name, type=data.type, url=data.url, host=data.host, port=data.port, method=(data.method or "GET").upper(), interval_seconds=data.interval_seconds, timeout_seconds=data.timeout_seconds, expected_status=data.expected_status, headers_enc=encrypt_dict(data.headers), auth_header_enc=encrypt_str(data.auth_header) if data.auth_header else None, allow_write_methods=data.allow_write_methods, expected_json_path=data.expected_json_path, expected_json_value=data.expected_json_value, check_ssl=data.check_ssl, is_public=data.is_public, allow_private=data.allow_private)
    db.add(s); audit(db, wid, user.id, "service.create", str(s.id), {"name":data.name}); db.commit(); db.refresh(s); return service_out(s)
@router.get("/{sid}")
def get_service(wid: uuid.UUID, sid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return service_out(_get_service(db, wid, sid))
@router.patch("/{sid}")
def patch_service(wid: uuid.UUID, sid: uuid.UUID, data: ServicePatch, ctx=Depends(require_role("engineer"))):
    user,m,db=ctx; s=_get_service(db, wid, sid)
    upd=data.model_dump(exclude_unset=True)
    if upd.get("allow_private") is True and m.role not in ("admin","owner"):
        raise HTTPException(403,"allow_private requires admin+")
    # An engineer must not retarget an admin-approved allow_private service
    # at a different private host (inheriting the admin opt-in), and turning
    # allow_private off must re-validate the existing target.
    if s.allow_private and ("url" in upd or "host" in upd) and m.role not in ("admin","owner"):
        raise HTTPException(403,"Changing the target of an allow_private service requires admin+")
    eff_private = upd.get("allow_private", s.allow_private)
    if upd.get("allow_private") is False and s.allow_private:
        if s.type in ("website","api") and s.url: validate_url(s.url, False)
        if s.type in ("tcp","dns") and s.host: validate_host(s.host, False)
    if "url" in upd and not upd["url"] and s.type in ("website","api"):
        raise HTTPException(400,"url required")
    if "host" in upd and not upd["host"] and s.type in ("tcp","dns"):
        raise HTTPException(400,"host required")
    eff_method = (upd.get("method") or s.method or "GET").upper()
    if eff_method not in ("GET","HEAD","POST","PUT","PATCH","DELETE"): raise HTTPException(400,"Invalid method")
    if eff_method in ("POST","PUT","PATCH","DELETE"):
        if (upd.get("type") or s.type)!="api": raise HTTPException(400,"Write methods only for api services")
        if not upd.get("allow_write_methods", s.allow_write_methods): raise HTTPException(400,"allow_write_methods=true required for destructive methods")
        if m.role not in ("admin","owner"): raise HTTPException(403,"Destructive methods require admin+")
    if "method" in upd and upd["method"]: upd["method"]=eff_method
    if upd.get("url"): validate_url(upd["url"], bool(eff_private))
    if upd.get("host"): validate_host(upd["host"], bool(eff_private))
    if "headers" in upd: s.headers_enc=encrypt_dict(upd.pop("headers"))
    if "auth_header" in upd:
        _ah=upd.pop("auth_header"); s.auth_header_enc=encrypt_str(_ah) if _ah else None
    for k,v in upd.items():
        if hasattr(s,k): setattr(s,k,v)
    audit(db, wid, user.id, "service.update", str(sid), upd); db.commit(); db.refresh(s); return service_out(s)
@router.delete("/{sid}")
def delete_service(wid: uuid.UUID, sid: uuid.UUID, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx; s=_get_service(db, wid, sid); db.delete(s); audit(db, wid, user.id, "service.delete", str(sid)); db.commit(); return {"ok": True}
@router.post("/{sid}/check")
def manual_check(wid: uuid.UUID, sid: uuid.UUID, ctx=Depends(require_role("engineer"))):
    user,_m,db=ctx; s=_get_service(db, wid, sid)
    # Manual checks fire real outbound requests (incl. write methods):
    # cap them so an engineer cannot use the backend as a request cannon.
    check_rate(f"manual-check:{sid}", 12, 60)
    chk=run_check(db, s); audit(db, wid, user.id, "service.check", str(sid)); db.commit(); return check_out(chk)
@router.get("/{sid}/checks")
def list_checks(wid: uuid.UUID, sid: uuid.UUID, from_: str=Query(None, alias="from"), to: str=Query(None), page: int=1, page_size: int=20, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; _get_service(db, wid, sid)
    q=db.query(HealthCheck).filter_by(service_id=sid).order_by(HealthCheck.checked_at.desc())
    for _val, _op in ((from_, ">="), (to, "<=")):
        if _val:
            try: _dt=datetime.fromisoformat(_val)
            except ValueError: raise HTTPException(400,"Invalid date filter")
            if _dt.tzinfo is None: _dt=_dt.replace(tzinfo=UTC)
            q=q.filter(HealthCheck.checked_at>=_dt) if _op==">=" else q.filter(HealthCheck.checked_at<=_dt)
    r=paginate(q, page, page_size); r["items"]=[check_out(c) for c in r["items"]]; return r
@router.get("/{sid}/metrics")
def metrics(wid: uuid.UUID, sid: uuid.UUID, range: str=Query("24h"), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; _get_service(db, wid, sid)
    days={"24h":1,"7d":7,"30d":30}.get(range,1)
    since=datetime.now(UTC)-timedelta(days=days)
    checks=db.query(HealthCheck).filter(HealthCheck.service_id==sid, HealthCheck.checked_at>=since).order_by(HealthCheck.checked_at).all()
    points=[{"t":iso(c.checked_at),"response_time_ms":c.response_time_ms,"up":1 if c.status=="up" else 0} for c in checks]
    total=len(checks); failed=sum(1 for c in checks if c.status!="up")
    vals=[c.response_time_ms for c in checks if c.response_time_ms is not None]
    avg=sum(vals)/len(vals) if vals else None
    p95=None
    if vals:
        s=sorted(vals); p95=s[int(0.95*(len(s)-1))]
    uptime=(total-failed)/total*100 if total else None
    return {"points":points,"uptime_pct":uptime,"avg_ms":avg,"p95_ms":p95,"checks_total":total,"checks_failed":failed}
@router.get("/{sid}/uptime")
def uptime(wid: uuid.UUID, sid: uuid.UUID, days: int=Query(30, ge=1, le=90), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; _get_service(db, wid, sid)
    since=datetime.now(UTC)-timedelta(days=days)
    checks=db.query(HealthCheck).filter(HealthCheck.service_id==sid, HealthCheck.checked_at>=since).all()
    by={}
    for c in checks:
        d=c.checked_at.date().isoformat(); by.setdefault(d, [0,0]); by[d][0]+=1; by[d][1]+= (1 if c.status!="up" else 0)
    out=[]
    for i in range(days):
        d=(datetime.now(UTC)-timedelta(days=days-1-i)).date().isoformat()
        tot,fail=by.get(d,[0,0]); out.append({"date":d,"uptime_pct":((tot-fail)/tot*100 if tot else None),"checks":tot,"failed":fail})
    return {"days":out}
