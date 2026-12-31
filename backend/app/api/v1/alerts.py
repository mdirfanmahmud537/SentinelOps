import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.config import settings
from app.core.deps import audit, member_ctx, paginate, require_role
from app.core.encryption import encrypt_dict
from app.models import AlertRule, Notification, NotificationChannel, Service
from app.schemas import AlertRuleIn, AlertRulePatch, ChannelIn, iso
from app.services.common import notif_out, rule_out

router=APIRouter(prefix="/workspaces/{wid}", tags=["alerts"])
def _validate_rule(db, wid, operator, severity, service_id):
    if operator is not None and operator not in ("gt","lt","gte","lte","eq"):
        raise HTTPException(400,"Invalid operator")
    if severity is not None and severity not in ("low","medium","high","critical"):
        raise HTTPException(400,"Invalid severity")
    if service_id is not None and not db.query(Service).filter_by(id=service_id, workspace_id=wid).first():
        raise HTTPException(400,"service_id must belong to this workspace")
@router.get("/alert-rules")
def list_rules(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return [rule_out(r) for r in db.query(AlertRule).filter_by(workspace_id=wid).all()]
@router.post("/alert-rules", status_code=201)
def create_rule(wid: uuid.UUID, data: AlertRuleIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx; _validate_rule(db, wid, data.operator, data.severity, data.service_id)
    r=AlertRule(workspace_id=wid, **data.model_dump()); db.add(r); audit(db, wid, user.id, "alert_rule.create", str(r.id)); db.commit(); db.refresh(r); return rule_out(r)
@router.patch("/alert-rules/{rid}")
def patch_rule(wid: uuid.UUID, rid: uuid.UUID, data: AlertRulePatch, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; r=db.query(AlertRule).filter_by(id=rid, workspace_id=wid).first()
    if not r: raise HTTPException(404,"Rule not found")
    upd=data.model_dump(exclude_unset=True)
    _validate_rule(db, wid, upd.get("operator"), upd.get("severity"), upd.get("service_id"))
    for k,v in upd.items(): setattr(r,k,v)
    db.commit(); return rule_out(r)
@router.delete("/alert-rules/{rid}")
def del_rule(wid: uuid.UUID, rid: uuid.UUID, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; r=db.query(AlertRule).filter_by(id=rid, workspace_id=wid).first()
    if not r: raise HTTPException(404,"Rule not found")
    db.delete(r); db.commit(); return {"ok": True}
@router.get("/notifications")
def list_notif(wid: uuid.UUID, unread_only: bool=Query(False), page: int=1, page_size: int=20, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; q=db.query(Notification).filter_by(workspace_id=wid)
    if unread_only: q=q.filter_by(read=False)
    q=q.order_by(Notification.created_at.desc()); r=paginate(q, page, page_size); r["items"]=[notif_out(n) for n in r["items"]]; return r
@router.post("/notifications/{nid}/read")
def read_one(wid: uuid.UUID, nid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; n=db.query(Notification).filter_by(id=nid, workspace_id=wid).first()
    if not n: raise HTTPException(404,"Notification not found")
    n.read=True; db.commit(); return notif_out(n)
@router.post("/notifications/read-all")
def read_all(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; db.query(Notification).filter_by(workspace_id=wid, read=False).update({"read":True}); db.commit(); return {"ok": True}
@router.get("/notification-channels")
def list_channels(wid: uuid.UUID, ctx=Depends(require_role("admin"))):
    _user,_m,db=ctx; out=[]
    for c in db.query(NotificationChannel).filter_by(workspace_id=wid).all():
        status=c.status
        if c.type=="email" and not (settings.SMTP_HOST or settings.RESEND_API_KEY): status="not_configured"
        out.append({"id":str(c.id),"type":c.type,"status":status,"created_at":iso(c.created_at)})
    return out
@router.post("/notification-channels", status_code=201)
def create_channel(wid: uuid.UUID, data: ChannelIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    if data.type not in ("email","telegram"): raise HTTPException(400,"Invalid type")
    c=NotificationChannel(workspace_id=wid, type=data.type, config_enc=encrypt_dict(data.config), status="not_configured" if (data.type=="email" and not (settings.SMTP_HOST or settings.RESEND_API_KEY)) else "configured")
    db.add(c); audit(db, wid, user.id, "channel.create", str(c.id), {"type":data.type}); db.commit(); db.refresh(c)
    return {"id":str(c.id),"type":c.type,"status":c.status,"created_at":iso(c.created_at)}
