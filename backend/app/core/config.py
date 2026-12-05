import os
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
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
    TELEGRAM_BOT_TOKEN: str = ""
    VERSION: str = "0.1.0"
    TESTING: bool = False
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

@lru_cache
def get_settings():
    return Settings()
settings = get_settings()
