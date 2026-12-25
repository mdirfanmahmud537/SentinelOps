import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.encryption import hash_token
from app.core.rate_limit import check_rate
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.db import get_db
from app.models import EmailToken, RefreshToken, User, Workspace, WorkspaceMember
from app.schemas import (
    ChangePwIn,
    ForgotIn,
    LoginIn,
    MePatch,
    RefreshIn,
    RegisterIn,
    ResetIn,
    VerifyIn,
)
from app.services.common import user_out, ws_out
from app.services.mail import send_token_email

log=logging.getLogger(__name__)
_DUMMY_HASH=hash_password("timing-equalisation-dummy")
router=APIRouter(prefix="/auth", tags=["auth"])
def _now(): return datetime.now(UTC)
def _issue_refresh(db, user):
    tok=create_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(tok), expires_at=_now()+timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)))
    return tok
def _tokens(db, user):
    return {"access_token": create_access_token(user.id), "refresh_token": _issue_refresh(db, user)}
@router.post("/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:register:{request.client.host if request.client else 'x'}", 10, 60)
    if db.query(User).filter_by(email=data.email).first(): raise HTTPException(400, "Email already registered")
    u=User(email=data.email, password_hash=hash_password(data.password), full_name=data.full_name)
    db.add(u); db.flush()
    ws=Workspace(name=f"{data.full_name}'s Workspace"); db.add(ws); db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=u.id, role="owner"))
    toks=_tokens(db, u); db.commit()
    return {"user": user_out(u), "access_token": toks["access_token"], "refresh_token": toks["refresh_token"], "workspace": ws_out(ws)}
@router.post("/login")
def login(data: LoginIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:login:{request.client.host if request.client else 'x'}", 10, 60)
    u=db.query(User).filter_by(email=data.email).first()
    # Always run bcrypt so unknown-email and wrong-password take similar time.
    ok=verify_password(data.password, u.password_hash if u else _DUMMY_HASH)
    if not u or not ok: raise HTTPException(401, "Invalid credentials")
    toks=_tokens(db, u); db.commit()
    return {"access_token": toks["access_token"], "refresh_token": toks["refresh_token"], "user": user_out(u)}
@router.post("/refresh")
def refresh(data: RefreshIn, db: Session=Depends(get_db)):
    rt=db.query(RefreshToken).filter_by(token_hash=hash_token(data.refresh_token), revoked=False).first()
    if not rt or rt.expires_at < _now(): raise HTTPException(401, "Invalid refresh token")
    rt.revoked=True; db.flush()
    user=db.get(User, rt.user_id)
    toks=_tokens(db, user); db.commit()
    return {"access_token": toks["access_token"], "refresh_token": toks["refresh_token"]}
@router.post("/logout")
def logout(data: RefreshIn, db: Session=Depends(get_db)):
    rt=db.query(RefreshToken).filter_by(token_hash=hash_token(data.refresh_token)).first()
    if rt: rt.revoked=True; db.commit()
    return {"ok": True}
@router.post("/forgot-password")
def forgot(data: ForgotIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:forgot:{request.client.host if request.client else 'x'}", 5, 60)
    u=db.query(User).filter_by(email=data.email).first()
    if u:
        tok=secrets.token_urlsafe(32)
        db.add(EmailToken(user_id=u.id, token_hash=hash_token(tok), kind="reset", expires_at=_now()+timedelta(hours=1)))
        db.commit(); send_token_email(u.email, "password reset", tok)
    return {"ok": True}
@router.post("/reset-password")
def reset(data: ResetIn, db: Session=Depends(get_db)):
    et=db.query(EmailToken).filter_by(token_hash=hash_token(data.token), kind="reset", used=False).first()
    if not et or et.expires_at < _now(): raise HTTPException(400, "Invalid or expired token")
    u=db.get(User, et.user_id); u.password_hash=hash_password(data.new_password); et.used=True
    db.query(RefreshToken).filter_by(user_id=u.id, revoked=False).update({"revoked": True})
    db.commit()
    return {"ok": True}
@router.post("/verify-email")
def verify(data: VerifyIn, db: Session=Depends(get_db)):
    et=db.query(EmailToken).filter_by(token_hash=hash_token(data.token), kind="verify", used=False).first()
    if not et or et.expires_at < _now(): raise HTTPException(400, "Invalid or expired token")
    u=db.get(User, et.user_id); u.email_verified=True; et.used=True; db.commit()
    return {"ok": True}
@router.get("/me")
def me(user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    mships=db.query(WorkspaceMember).filter_by(user_id=user.id).all()
    wss=[]
    for m in mships:
        w=db.get(Workspace, m.workspace_id)
        if w: wss.append({"id":str(w.id),"name":w.name,"role":m.role})
    return {"user": user_out(user), "workspaces": wss}
@router.patch("/me")
def patch_me(data: MePatch, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    if data.full_name is not None: user.full_name=data.full_name
    if data.timezone is not None: user.timezone=data.timezone
    if data.language is not None: user.language=data.language
    db.commit(); return user_out(user)
@router.post("/change-password")
def change_pw(data: ChangePwIn, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    if not verify_password(data.current_password, user.password_hash): raise HTTPException(400, "Current password incorrect")
    user.password_hash=hash_password(data.new_password)
    db.query(RefreshToken).filter_by(user_id=user.id, revoked=False).update({"revoked": True})
    db.commit(); return {"ok": True}
