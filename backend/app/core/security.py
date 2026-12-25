import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings


def hash_password(p):
    # bcrypt silently truncates past 72 bytes: distinct passwords sharing a
    # 72-byte prefix would collide. Schemas reject these; guard here too.
    if len(p.encode()) > 72: raise ValueError("password exceeds 72 bytes")
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()
def verify_password(p, h):
    try: return bcrypt.checkpw(p.encode(), h.encode())
    except (ValueError, TypeError): return False
def _now(): return datetime.now(UTC)
def create_access_token(user_id, expires_minutes=None):
    exp = _now() + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "type": "access", "exp": exp, "iat": _now()}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
def create_refresh_token():
    return secrets.token_urlsafe(48)
def decode_token(t):
    return jwt.decode(t, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
