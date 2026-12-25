import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.broadcast import broadcaster
from app.core.deps import audit, ensure_aware, member_ctx, paginate, require_role
from app.models import Incident, IncidentComment, IncidentEvent, WorkspaceMember
from app.schemas import AssignIn, CommentIn, ResolveIn, iso
from app.services.common import incident_out

router=APIRouter(prefix="/workspaces/{wid}/incidents", tags=["incidents"])
def _get(db, wid, iid):
    i=db.query(Incident).filter_by(id=iid, workspace_id=wid).first()
    if not i: raise HTTPException(404,"Incident not found")
    return i
def _event(db, inc, etype, msg, actor=None):
    db.add(IncidentEvent(incident_id=inc.id, event_type=etype, message=msg, actor_id=actor))
@router.get("")
def list_inc(wid: uuid.UUID, status: str=Query(None), severity: str=Query(None), service_id: str=Query(None), page: int=1, page_size: int=20, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; q=db.query(Incident).filter_by(workspace_id=wid)
    if status: q=q.filter_by(status=status)
    if severity: q=q.filter_by(severity=severity)
    if service_id:
        try: q=q.filter_by(service_id=uuid.UUID(service_id))
        except ValueError: raise HTTPException(400,"Invalid service_id")
    q=q.order_by(Incident.detected_at.desc()); r=paginate(q, page, page_size); r["items"]=[incident_out(i) for i in r["items"]]; return r
@router.get("/{iid}")
def get_inc(wid: uuid.UUID, iid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; i=_get(db, wid, iid)
    timeline=[{"id":str(e.id),"event_type":e.event_type,"message":e.message,"created_at":iso(e.created_at)} for e in db.query(IncidentEvent).filter_by(incident_id=iid).order_by(IncidentEvent.created_at).all()]
    comments=[{"id":str(c.id),"user_id":str(c.user_id) if c.user_id else None,"body":c.body,"created_at":iso(c.created_at)} for c in db.query(IncidentComment).filter_by(incident_id=iid).order_by(IncidentComment.created_at).all()]
    d=incident_out(i); d["timeline"]=timeline; d["comments"]=comments; return d
_OPEN=("detected","acknowledged","investigating")
def _transition(wid, iid, ctx, new_status, event_type):
    user,_m,db=ctx; i=_get(db, wid, iid)
    # Guard the state machine: e.g. acknowledging a resolved incident left
    # resolved_at/duration set on an "acknowledged" incident.
    if new_status in ("acknowledged","investigating","resolved") and i.status not in _OPEN:
        raise HTTPException(409,f"Incident is {i.status}")
    if new_status=="detected" and i.status!="resolved":
        raise HTTPException(409,f"Incident is {i.status}")
    i.status=new_status
    if new_status=="detected":
        i.resolved_at=None; i.duration_seconds=None
    if new_status=="acknowledged": i.acknowledged_at=datetime.now(UTC)
    if new_status=="resolved":
        i.resolved_at=datetime.now(UTC)
        if i.detected_at: i.duration_seconds=int((i.resolved_at-ensure_aware(i.detected_at)).total_seconds())
    _event(db, i, event_type, f"Status changed to {new_status}", user.id)
    audit(db, wid, user.id, f"incident.{event_type}", str(iid)); db.commit(); db.refresh(i)
    broadcaster.publish(wid, "incident", incident_out(i)); return incident_out(i)
@router.post("/{iid}/acknowledge")
def ack(wid: uuid.UUID, iid: uuid.UUID, ctx=Depends(require_role("engineer"))): return _transition(wid, iid, ctx, "acknowledged", "acknowledged")
@router.post("/{iid}/investigate")
def inv(wid: uuid.UUID, iid: uuid.UUID, ctx=Depends(require_role("engineer"))): return _transition(wid, iid, ctx, "investigating", "investigating")
@router.post("/{iid}/resolve")
def resolve(wid: uuid.UUID, iid: uuid.UUID, data: ResolveIn, ctx=Depends(require_role("engineer"))):
    _user,_m,db=ctx; i=_get(db, wid, iid)
    if data.resolution_notes: i.resolution_notes=data.resolution_notes
    if data.root_cause: i.root_cause=data.root_cause
    return _transition(wid, iid, ctx, "resolved", "resolved")
@router.post("/{iid}/reopen")
def reopen(wid: uuid.UUID, iid: uuid.UUID, ctx=Depends(require_role("engineer"))):
    return _transition(wid, iid, ctx, "detected", "reopened")
@router.post("/{iid}/assign")
def assign(wid: uuid.UUID, iid: uuid.UUID, data: AssignIn, ctx=Depends(require_role("engineer"))):
    user,_m,db=ctx; i=_get(db, wid, iid)
    # Assignee must be a member of this workspace (was: any UUID, incl.
    # other workspaces' users, or a nonexistent id -> FK 500).
    if not db.query(WorkspaceMember).filter_by(workspace_id=wid, user_id=data.user_id).first():
        raise HTTPException(400,"Assignee is not a workspace member")
    i.assigned_to=data.user_id; _event(db, i, "assigned", f"Assigned to {data.user_id}", user.id); db.commit(); return incident_out(i)
@router.post("/{iid}/comments")
def comment(wid: uuid.UUID, iid: uuid.UUID, data: CommentIn, ctx=Depends(require_role("engineer"))):
    user,_m,db=ctx; _get(db, wid, iid)
    c=IncidentComment(incident_id=iid, user_id=user.id, body=data.body); db.add(c); audit(db, wid, user.id, "incident.comment", str(iid)); db.commit(); db.refresh(c)
    return {"id":str(c.id),"user_id":str(c.user_id),"body":c.body,"created_at":iso(c.created_at)}
