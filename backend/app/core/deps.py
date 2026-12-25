import uuid
from datetime import UTC

import jwt
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.encryption import hash_token
from app.core.security import decode_token
from app.db import get_db
from app.models import ApiKey, User, WorkspaceMember

ROLE_RANK={"viewer":1,"engineer":2,"admin":3,"owner":4}
def ensure_aware(dt):
    """Treat naive datetimes (some drivers/columns) as UTC instead of
    crashing on aware-vs-naive comparison."""
    if dt is None: return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
bearer=HTTPBearer(auto_error=False)
def get_current_user(creds: HTTPAuthorizationCredentials=Depends(bearer), db: Session=Depends(get_db)):
    if not creds: raise HTTPException(401,"Not authenticated")
    try: payload=decode_token(creds.credentials)
    except jwt.PyJWTError: raise HTTPException(401,"Invalid token")
    if payload.get("type")!="access": raise HTTPException(401,"Invalid token")
    try: uid=uuid.UUID(str(payload.get("sub","")))
    except ValueError: raise HTTPException(401,"Invalid token")
    user=db.get(User, uid)
    if not user: raise HTTPException(401,"User not found")
    return user
def get_membership(wid: uuid.UUID, user: User, db: Session):
    m=db.query(WorkspaceMember).filter_by(workspace_id=wid, user_id=user.id).first()
    if not m: raise HTTPException(403,"Not a workspace member")
    return m
def require_role(min_role):
    def dep(wid: uuid.UUID, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
        m=get_membership(wid, user, db)
        if ROLE_RANK.get(m.role,0) < ROLE_RANK[min_role]: raise HTTPException(403,"Insufficient role")
        return (user, m, db)
    return dep
def member_ctx(wid: uuid.UUID, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    m=get_membership(wid, user, db); return (user, m, db)
def paginate(q, page, page_size):
    page=min(10000,max(1,page)); page_size=min(100,max(1,page_size))
    total=q.count(); items=q.offset((page-1)*page_size).limit(page_size).all()
    pages=(total+page_size-1)//page_size if total else 0
    return {"items":items,"total":total,"page":page,"page_size":page_size,"pages":pages}
def audit(db, workspace_id, actor_id, action, resource="", details=None):
    from app.models import AuditLog
    db.add(AuditLog(workspace_id=workspace_id, actor_id=actor_id, action=action, resource=resource, details=details or {}))
def get_api_key_auth(x_api_key: str=Header(None), db: Session=Depends(get_db)):
    if not x_api_key: raise HTTPException(401,"Missing X-API-Key")
    k=db.query(ApiKey).filter_by(key_hash=hash_token(x_api_key), revoked=False).first()
    if not k: raise HTTPException(401,"Invalid API key")
    # NOTE: scopes are stored but not enforced anywhere yet (no route uses
    # API-key auth); record usage so stale keys are at least visible.
    from datetime import UTC, datetime
    k.last_used_at=datetime.now(UTC); db.commit()
    return k
