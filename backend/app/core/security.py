import bcrypt, jwt, secrets
from datetime import datetime, timedelta, timezone
from app.core.config import settings
def hash_password(p): return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()
def verify_password(p, h):
    try: return bcrypt.checkpw(p.encode(), h.encode())
    except Exception: return False
def _now(): return datetime.now(timezone.utc)
def create_access_token(user_id, expires_minutes=None):
    exp = _now() + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "type": "access", "exp": exp, "iat": _now()}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
def create_refresh_token():
    return secrets.token_urlsafe(48)
def decode_token(t):
    return jwt.decode(t, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
