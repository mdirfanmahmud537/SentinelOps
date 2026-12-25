import secrets
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.deps import audit, member_ctx, paginate, require_role
from app.core.encryption import hash_token
from app.models import Agent, ApiKey, AuditLog, RecoveryExecution, Service, Workspace
from app.monitoring.checker import run_check
from app.schemas import ApiKeyIn, RecoveryIn, SettingsIn, iso
from app.services.common import audit_out

router=APIRouter(prefix="/workspaces/{wid}", tags=["admin"])
@router.get("/audit-logs")
def audit_logs(wid: uuid.UUID, from_: str=Query(None, alias="from"), to: str=Query(None), actor: str=Query(None), action: str=Query(None), page: int=1, page_size: int=20, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; q=db.query(AuditLog).filter_by(workspace_id=wid)
    if actor:
        try: q=q.filter_by(actor_id=uuid.UUID(actor))
        except ValueError: pass
    if action: q=q.filter(AuditLog.action.ilike(f"%{action}%"))
    if from_:
        try: q=q.filter(AuditLog.created_at>=datetime.fromisoformat(from_))
        except ValueError: pass
    if to:
        try: q=q.filter(AuditLog.created_at<=datetime.fromisoformat(to))
        except ValueError: pass
    q=q.order_by(AuditLog.created_at.desc()); r=paginate(q, page, page_size); r["items"]=[audit_out(a) for a in r["items"]]; return r
@router.get("/settings")
def get_settings(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; w=db.get(Workspace, wid); s=w.settings_json or {}
    return {"monitoring_defaults":s.get("monitoring_defaults",{}),"thresholds":s.get("thresholds",{}),"retention_days":s.get("retention_days",90),"timezone":s.get("timezone","UTC"),"language":s.get("language","en"),"notification_prefs":s.get("notification_prefs",{})}
@router.patch("/settings")
def patch_settings(wid: uuid.UUID, data: SettingsIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx; w=db.get(Workspace, wid); s=dict(w.settings_json or {})
    for k,v in data.model_dump(exclude_unset=True).items():
        if v is not None: s[k]=v
    w.settings_json=s; audit(db, wid, user.id, "settings.update", str(wid)); db.commit()
    return {"monitoring_defaults":s.get("monitoring_defaults",{}),"thresholds":s.get("thresholds",{}),"retention_days":s.get("retention_days",90),"timezone":s.get("timezone","UTC"),"language":s.get("language","en"),"notification_prefs":s.get("notification_prefs",{})}
@router.get("/api-keys")
def list_keys(wid: uuid.UUID, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; return [{"id":str(k.id),"name":k.name,"key_prefix":k.key_prefix,"scopes":k.scopes or [],"created_at":iso(k.created_at)} for k in db.query(ApiKey).filter_by(workspace_id=wid, revoked=False).all()]
@router.post("/api-keys", status_code=201)
def create_key(wid: uuid.UUID, data: ApiKeyIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    if not set(data.scopes) <= {"read","write"}: raise HTTPException(400,"Invalid scopes")
    raw="sk-"+secrets.token_urlsafe(32)
    k=ApiKey(workspace_id=wid, name=data.name, key_hash=hash_token(raw), key_prefix=raw[:8], scopes=data.scopes, created_by=user.id)
    db.add(k); audit(db, wid, user.id, "api_key.create", str(k.id)); db.commit(); db.refresh(k)
    return {"id":str(k.id),"name":k.name,"key":raw}
@router.delete("/api-keys/{kid}")
def del_key(wid: uuid.UUID, kid: uuid.UUID, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; k=db.query(ApiKey).filter_by(id=kid, workspace_id=wid).first()
    if not k: raise HTTPException(404,"API key not found")
    k.revoked=True; db.commit(); return {"ok": True}
ACTIONS=[{"id":"recheck-service","label":"Recheck service","description":"Run an immediate health check on a service","risk":"low"},{"id":"restart-agent-collection","label":"Restart agent collection","description":"Mark an agent offline so it re-registers / resumes collection on next heartbeat","risk":"medium"}]
@router.get("/recovery-actions")
def list_actions(wid: uuid.UUID, ctx=Depends(require_role("admin"))):
    return ACTIONS
@router.post("/recovery-actions/{aid}/execute")
def execute_action(wid: uuid.UUID, aid: str, data: RecoveryIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    if aid not in ("recheck-service","restart-agent-collection"): raise HTTPException(400,"Unknown recovery action")
    if not data.dry_run and not data.confirm: raise HTTPException(400,"confirm=true required unless dry_run")
    result={}
    if aid=="recheck-service":
        if not data.service_id: raise HTTPException(400,"service_id required")
        s=db.query(Service).filter_by(id=data.service_id, workspace_id=wid).first()
        if not s: raise HTTPException(404,"Service not found")
        if data.dry_run: result={"would_check":str(s.id),"service":s.name}
        else:
            chk=run_check(db, s); result={"check_id":str(chk.id),"status":chk.status}
    else:
        if not data.agent_id: raise HTTPException(400,"agent_id required")
        a=db.query(Agent).filter_by(id=data.agent_id, workspace_id=wid).first()
        if not a: raise HTTPException(404,"Agent not found")
        if data.dry_run: result={"would_restart":str(a.id),"agent":a.name}
        else: a.status="offline"; result={"agent":str(a.id),"status":"offline"}
    # Store only the id the action actually used (the other was stored
    # unvalidated: cross-workspace reference or FK-violation 500).
    ex=RecoveryExecution(workspace_id=wid, action_id=aid, dry_run=data.dry_run, result=result, actor_id=user.id,
                         service_id=data.service_id if aid=="recheck-service" else None,
                         agent_id=data.agent_id if aid=="restart-agent-collection" else None)
    db.add(ex); audit(db, wid, user.id, "recovery.execute", aid, result); db.commit(); db.refresh(ex)
    return {"execution_id":str(ex.id),"dry_run":data.dry_run,"result":result}
@router.get("/recovery-actions/executions")
def list_executions(wid: uuid.UUID, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; return [{"id":str(e.id),"action_id":e.action_id,"dry_run":e.dry_run,"result":e.result,"created_at":iso(e.created_at)} for e in db.query(RecoveryExecution).filter_by(workspace_id=wid).order_by(RecoveryExecution.created_at.desc()).limit(50).all()]
