import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import ROLE_RANK, audit, get_current_user, member_ctx, require_role
from app.core.encryption import hash_token
from app.db import get_db
from app.models import Invite, User, Workspace, WorkspaceMember
from app.schemas import InviteIn, MemberRoleIn, WorkspaceIn, iso
from app.services.common import ws_out

router=APIRouter(prefix="/workspaces", tags=["workspaces"])
def _now(): return datetime.now(UTC)
@router.get("")
def list_ws(user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    out=[]
    for m in db.query(WorkspaceMember).filter_by(user_id=user.id).all():
        w=db.get(Workspace, m.workspace_id)
        if w: out.append(ws_out(w, m.role))
    return out
@router.post("", status_code=201)
def create_ws(data: WorkspaceIn, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    w=Workspace(name=data.name); db.add(w); db.flush()
    db.add(WorkspaceMember(workspace_id=w.id, user_id=user.id, role="owner")); db.commit()
    return ws_out(w, "owner")
@router.get("/{wid}")
def get_ws(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,m,db=ctx; w=db.get(Workspace, wid); return ws_out(w, m.role)
@router.patch("/{wid}")
def patch_ws(wid: uuid.UUID, data: WorkspaceIn, ctx=Depends(require_role("admin"))):
    user,m,db=ctx; w=db.get(Workspace, wid); w.name=data.name; audit(db, wid, user.id, "workspace.update", str(wid), {"name":data.name}); db.commit(); return ws_out(w, m.role)
@router.delete("/{wid}")
def delete_ws(wid: uuid.UUID, ctx=Depends(require_role("owner"))):
    _user,_m,db=ctx; w=db.get(Workspace, wid); db.delete(w); db.commit(); return {"ok": True}
@router.get("/{wid}/members")
def members(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; out=[]
    for mem in db.query(WorkspaceMember).filter_by(workspace_id=wid).all():
        u=db.get(User, mem.user_id)
        out.append({"user_id":str(mem.user_id),"email":u.email if u else "","full_name":u.full_name if u else "","role":mem.role,"joined_at":iso(mem.joined_at)})
    return out
@router.post("/{wid}/invites", status_code=201)
def create_invite(wid: uuid.UUID, data: InviteIn, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    if data.role not in ROLE_RANK: raise HTTPException(400,"Invalid role")
    tok=secrets.token_urlsafe(32)
    inv=Invite(workspace_id=wid, email=data.email, role=data.role, token=hash_token(tok), expires_at=_now()+timedelta(days=7), created_by=user.id)
    db.add(inv); audit(db, wid, user.id, "invite.create", str(inv.id), {"email":data.email,"role":data.role}); db.commit(); db.refresh(inv)
    return {"id":str(inv.id),"email":inv.email,"role":inv.role,"token":tok,"expires_at":iso(inv.expires_at)}
@router.patch("/{wid}/members/{user_id}")
def patch_member(wid: uuid.UUID, user_id: uuid.UUID, data: MemberRoleIn, ctx=Depends(require_role("admin"))):
    user,m,db=ctx
    if data.role not in ROLE_RANK: raise HTTPException(400,"Invalid role")
    if data.role=="owner" and m.role!="owner": raise HTTPException(403,"Only owner can grant owner")
    if m.role=="admin" and data.role=="owner": raise HTTPException(403,"Admin cannot grant owner")
    target=db.query(WorkspaceMember).filter_by(workspace_id=wid, user_id=user_id).first()
    if not target: raise HTTPException(404,"Member not found")
    if target.role=="owner" and m.role!="owner": raise HTTPException(403,"Only owner can change an owner's role")
    if target.role=="owner" and data.role!="owner" and db.query(WorkspaceMember).filter_by(workspace_id=wid, role="owner").count()<=1: raise HTTPException(400,"Cannot demote sole owner")
    target.role=data.role; audit(db, wid, user.id, "member.role_change", str(user_id), {"role":data.role}); db.commit()
    return {"ok": True}
@router.delete("/{wid}/members/{user_id}")
def delete_member(wid: uuid.UUID, user_id: uuid.UUID, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    if str(user_id)==str(user.id):
        owners=db.query(WorkspaceMember).filter_by(workspace_id=wid, role="owner").count()
        if owners<=1: raise HTTPException(400,"Cannot remove sole owner")
    target=db.query(WorkspaceMember).filter_by(workspace_id=wid, user_id=user_id).first()
    if not target: raise HTTPException(404,"Member not found")
    if target.role=="owner" and _m.role!="owner": raise HTTPException(403,"Only owner can remove an owner")
    if target.role=="owner" and db.query(WorkspaceMember).filter_by(workspace_id=wid, role="owner").count()<=1: raise HTTPException(400,"Cannot remove sole owner")
    db.delete(target); audit(db, wid, user.id, "member.remove", str(user_id)); db.commit(); return {"ok": True}

invites_router=APIRouter(tags=["invites"])
@invites_router.get("/invites/{token}")
def get_invite(token: str, db: Session=Depends(get_db)):
    inv=db.query(Invite).filter_by(token=hash_token(token), used=False).first()
    if not inv or inv.expires_at < _now(): raise HTTPException(404,"Invite not found or expired")
    w=db.get(Workspace, inv.workspace_id)
    return {"email":inv.email,"workspace_name":w.name if w else "","role":inv.role,"expires_at":iso(inv.expires_at)}
@invites_router.post("/invites/{token}/accept")
def accept_invite(token: str, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    inv=db.query(Invite).filter_by(token=hash_token(token), used=False).first()
    if not inv or inv.expires_at < _now(): raise HTTPException(404,"Invite not found or expired")
    if inv.email.lower() != user.email.lower(): raise HTTPException(403,"Invite was issued to a different email")
    if db.query(WorkspaceMember).filter_by(workspace_id=inv.workspace_id, user_id=user.id).first(): raise HTTPException(400,"Already a member")
    db.add(WorkspaceMember(workspace_id=inv.workspace_id, user_id=user.id, role=inv.role)); inv.used=True; db.commit()
    return {"ok": True, "workspace_id": str(inv.workspace_id)}
