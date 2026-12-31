from functools import lru_cache

from pydantic import ConfigDict, model_validator
from pydantic_settings import BaseSettings

_WEAK_SECRETS = {"dev-secret-change-me", "CHANGE_ME_GENERATE_WITH_openssl_rand_hex_32"}


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://sentinelops:password@localhost:5432/sentinelops"
    SECRET_KEY: str = "dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ENCRYPTION_KEY: str = ""
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:5173"
    DEFAULT_CHECK_INTERVAL_SECONDS: int = 60
    MIN_CHECK_INTERVAL_SECONDS: int = 30
    CHECK_TIMEOUT_SECONDS: int = 10
    MAX_RESPONSE_BYTES: int = 5242880
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@example.com"
    RESEND_API_KEY: str = ""
    RESEND_FROM: str = "onboarding@resend.dev"
    TELEGRAM_BOT_TOKEN: str = ""
    VERSION: str = "0.1.0"
    TESTING: bool = False
    # OpenAPI/Swagger UI is off unless explicitly enabled (local dev);
    # a public deploy should not expose the full API surface at /docs.
    ENABLE_API_DOCS: bool = False
    TRUSTED_PROXY_CIDRS: str = ""  # comma CIDRs; empty = trust only private/loopback peers for XFF

    @model_validator(mode="after")
    def _normalise(self):
        # Neon/Render hand out postgres:// or postgresql:// URLs; SQLAlchemy
        # would then look for psycopg2 (not installed). Pin the psycopg3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if self.DATABASE_URL.startswith(prefix):
                self.DATABASE_URL = "postgresql+psycopg://" + self.DATABASE_URL[len(prefix):]
                break
        if self.FRONTEND_URL.strip() == "*":
            raise ValueError("FRONTEND_URL must be a concrete origin, not '*' (CORS + credentials)")
        if self.ENCRYPTION_KEY:
            # Fail at startup, not with a 500 on first service/channel create.
            import base64
            try:
                raw = base64.urlsafe_b64decode(self.ENCRYPTION_KEY.encode())
            except Exception:
                raw = b""
            if len(raw) != 32:
                raise ValueError("ENCRYPTION_KEY must be a Fernet key (urlsafe-base64 of 32 bytes)")
        return self

    @model_validator(mode="after")
    def _reject_weak_secret(self):
        # Fail closed: never sign JWTs with the shipped placeholder secret
        # outside tests. Local dev must set a real SECRET_KEY in .env
        # (see .env.example: openssl rand -hex 32).
        if not self.TESTING and (self.SECRET_KEY in _WEAK_SECRETS or len(self.SECRET_KEY) < 32):
            raise ValueError(
                "SECRET_KEY is unset, a placeholder, or shorter than 32 chars; "
                "set a strong SECRET_KEY in .env (openssl rand -hex 32)"
            )
        if self.JWT_ALGORITHM not in ("HS256", "HS384", "HS512"):
            raise ValueError("JWT_ALGORITHM must be HS256, HS384, or HS512")
        return self


@lru_cache
def get_settings():
    return Settings()


settings = get_settings()
