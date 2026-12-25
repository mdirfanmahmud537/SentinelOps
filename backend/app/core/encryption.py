import base64
import hashlib
import json
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

log = logging.getLogger(__name__)
_warned = False
def _fernet():
    key = settings.ENCRYPTION_KEY
    if not key:
        # dev fallback: deterministic key derived from SECRET_KEY (never for prod secrets rotation)
        raw = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        key = base64.urlsafe_b64encode(raw).decode()
        global _warned
        if not _warned:
            _warned = True
            log.warning("ENCRYPTION_KEY not set; deriving key from SECRET_KEY "
                        "(rotating SECRET_KEY will make stored secrets undecryptable)")
    return Fernet(key.encode() if isinstance(key, str) else key)
def encrypt_str(v):
    if v is None: return None
    return _fernet().encrypt(v.encode()).decode()
def decrypt_str(v):
    if v is None: return None
    try: return _fernet().decrypt(v.encode()).decode()
    except (InvalidToken, ValueError, TypeError): return None
def encrypt_dict(d):
    if not d: return None
    return encrypt_str(json.dumps(d))
def decrypt_dict(v):
    if not v: return {}
    s = decrypt_str(v)
    try: return json.loads(s) if s else {}
    except ValueError: return {}
def hash_token(t): return hashlib.sha256(t.encode()).hexdigest()
