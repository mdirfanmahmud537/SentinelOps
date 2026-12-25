import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import ensure_aware, get_current_user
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
def _norm(email): return str(email).strip().lower()
def _ip(request): return request.client.host if request and request.client else "x"
@router.post("/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:register:{_ip(request)}", 10, 60)
    # Emails are case-insensitive here: without normalising, A@x.com and
    # a@x.com became two accounts and invite email-matching was bypassable.
    email=_norm(data.email)
    if db.query(User).filter_by(email=email).first(): raise HTTPException(400, "Email already registered")
    u=User(email=email, password_hash=hash_password(data.password), full_name=data.full_name)
    db.add(u); db.flush()
    ws=Workspace(name=f"{data.full_name}'s Workspace"); db.add(ws); db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=u.id, role="owner"))
    # Issue the email-verification token (the verify endpoint existed but no
    # token was ever created, so email_verified could never become true).
    vtok=secrets.token_urlsafe(32)
    db.add(EmailToken(user_id=u.id, token_hash=hash_token(vtok), kind="verify", expires_at=_now()+timedelta(days=7)))
    toks=_tokens(db, u); db.commit()
    send_token_email(email, "email verification", vtok)
    return {"user": user_out(u), "access_token": toks["access_token"], "refresh_token": toks["refresh_token"], "workspace": ws_out(ws)}
@router.post("/login")
def login(data: LoginIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:login:{_ip(request)}", 10, 60)
    u=db.query(User).filter_by(email=_norm(data.email)).first()
    # Always run bcrypt so unknown-email and wrong-password take similar time.
    ok=verify_password(data.password, u.password_hash if u else _DUMMY_HASH)
    if not u or not ok: raise HTTPException(401, "Invalid credentials")
    toks=_tokens(db, u); db.commit()
    return {"access_token": toks["access_token"], "refresh_token": toks["refresh_token"], "user": user_out(u)}
@router.post("/refresh")
def refresh(data: RefreshIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:refresh:{_ip(request)}", 30, 60)
    rt=db.query(RefreshToken).filter_by(token_hash=hash_token(data.refresh_token), revoked=False).first()
    if not rt or ensure_aware(rt.expires_at) < _now(): raise HTTPException(401, "Invalid refresh token")
    # Atomic claim: two concurrent refreshes of the same token must not both
    # succeed (check-then-set race). Only the UPDATE that flips revoked wins.
    claimed=db.query(RefreshToken).filter_by(id=rt.id, revoked=False).update({"revoked": True})
    if claimed!=1:
        db.rollback(); raise HTTPException(401, "Invalid refresh token")
    user=db.get(User, rt.user_id)
    if not user:
        db.rollback(); raise HTTPException(401, "Invalid refresh token")
    toks=_tokens(db, user); db.commit()
    return {"access_token": toks["access_token"], "refresh_token": toks["refresh_token"]}
@router.post("/logout")
def logout(data: RefreshIn, db: Session=Depends(get_db)):
    rt=db.query(RefreshToken).filter_by(token_hash=hash_token(data.refresh_token)).first()
    if rt: rt.revoked=True; db.commit()
    return {"ok": True}
@router.post("/forgot-password")
def forgot(data: ForgotIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING:
        check_rate(f"auth:forgot:{_ip(request)}", 5, 60)
        # Per-recipient cap so rotating IPs cannot email-bomb one victim.
        check_rate(f"auth:forgot-email:{hash_token(_norm(data.email))}", 5, 3600)
    u=db.query(User).filter_by(email=_norm(data.email)).first()
    if u:
        tok=secrets.token_urlsafe(32)
        # Only the newest reset link stays valid.
        db.query(EmailToken).filter_by(user_id=u.id, kind="reset", used=False).update({"used": True})
        db.add(EmailToken(user_id=u.id, token_hash=hash_token(tok), kind="reset", expires_at=_now()+timedelta(hours=1)))
        db.commit(); send_token_email(u.email, "password reset", tok)
    return {"ok": True}
@router.post("/reset-password")
def reset(data: ResetIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:reset:{_ip(request)}", 10, 60)
    et=db.query(EmailToken).filter_by(token_hash=hash_token(data.token), kind="reset", used=False).first()
    if not et or ensure_aware(et.expires_at) < _now(): raise HTTPException(400, "Invalid or expired token")
    claimed=db.query(EmailToken).filter_by(id=et.id, used=False).update({"used": True})
    if claimed!=1:
        db.rollback(); raise HTTPException(400, "Invalid or expired token")
    u=db.get(User, et.user_id)
    if not u:
        db.rollback(); raise HTTPException(400, "Invalid or expired token")
    u.password_hash=hash_password(data.new_password)
    # Kill every other outstanding email token + refresh token for the user.
    db.query(EmailToken).filter_by(user_id=u.id, used=False).update({"used": True})
    db.query(RefreshToken).filter_by(user_id=u.id, revoked=False).update({"revoked": True})
    db.commit()
    return {"ok": True}
@router.post("/verify-email")
def verify(data: VerifyIn, request: Request, db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:verify:{_ip(request)}", 10, 60)
    et=db.query(EmailToken).filter_by(token_hash=hash_token(data.token), kind="verify", used=False).first()
    if not et or ensure_aware(et.expires_at) < _now(): raise HTTPException(400, "Invalid or expired token")
    claimed=db.query(EmailToken).filter_by(id=et.id, used=False).update({"used": True})
    if claimed!=1:
        db.rollback(); raise HTTPException(400, "Invalid or expired token")
    u=db.get(User, et.user_id)
    if not u:
        db.rollback(); raise HTTPException(400, "Invalid or expired token")
    u.email_verified=True; db.commit()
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
def change_pw(data: ChangePwIn, request: Request, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    if not settings.TESTING: check_rate(f"auth:change-pw:{user.id}", 10, 60)
    if not verify_password(data.current_password, user.password_hash): raise HTTPException(400, "Current password incorrect")
    user.password_hash=hash_password(data.new_password)
    db.query(EmailToken).filter_by(user_id=user.id, used=False).update({"used": True})
    db.query(RefreshToken).filter_by(user_id=user.id, revoked=False).update({"revoked": True})
    db.commit(); return {"ok": True}
