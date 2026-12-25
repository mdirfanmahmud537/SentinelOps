from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

_pool = {} if settings.DATABASE_URL.startswith("sqlite") else {
    "pool_size": 5, "max_overflow": 5, "pool_recycle": 1800, "pool_timeout": 10}
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, **_pool)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
class Base(DeclarativeBase): pass
def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()
