import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.admin import router as admin_router
from app.api.v1.agents import ingest_router, servers_router
from app.api.v1.agents import router as agent_router
from app.api.v1.ai import router as ai_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.dashboard import router as dash_router
from app.api.v1.dashboard import ws_router as ws_rt_router
from app.api.v1.incidents import router as inc_router
from app.api.v1.services import router as svc_router
from app.api.v1.status_pages import public_router
from app.api.v1.status_pages import router as sp_router
from app.api.v1.workspaces import invites_router
from app.api.v1.workspaces import router as ws_router
from app.core.broadcast import broadcaster
from app.core.config import settings
from app.db import SessionLocal

logging.basicConfig(level=logging.INFO)
@asynccontextmanager
async def lifespan(app):
    broadcaster.register_loop(asyncio.get_running_loop())
    try:
        from app.monitoring.scheduler import start_scheduler
        start_scheduler()
    except Exception as e:  # noqa: BLE001 - app must still start if the scheduler fails
        logging.getLogger(__name__).warning("scheduler start failed: %s", e)
    yield
    try:
        from app.monitoring.scheduler import stop_scheduler
        stop_scheduler()
    except Exception as e:  # noqa: BLE001 - shutdown must not fail on scheduler stop
        logging.getLogger(__name__).warning("scheduler stop failed: %s", e)
_docs = settings.ENABLE_API_DOCS
app=FastAPI(title="SentinelOps", version=settings.VERSION, lifespan=lifespan,
            docs_url="/docs" if _docs else None,
            redoc_url="/redoc" if _docs else None,
            openapi_url="/openapi.json" if _docs else None)
# Only allow the localhost dev origin when the configured frontend is itself
# local; a production deploy should not trust http://localhost:5173.
_origins=[settings.FRONTEND_URL]
if "localhost" in settings.FRONTEND_URL or "127.0.0.1" in settings.FRONTEND_URL:
    _origins.append("http://localhost:5173")
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Agent-Key", "X-API-Key"])
@app.middleware("http")
async def _security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    # HSTS is ignored by browsers over plain HTTP, so it is safe locally too.
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response
@app.get("/health")
def health():
    db=SessionLocal()
    try:
        db.execute(text("SELECT 1")); db_ok="ok"
    except SQLAlchemyError: db_ok="error"
    finally: db.close()
    # 503 when the DB is unreachable so platform health checks actually fail
    # (previously always 200/"ok", masking a dead database).
    body={"status":"ok" if db_ok=="ok" else "degraded","db":db_ok,"version":settings.VERSION}
    return body if db_ok=="ok" else JSONResponse(body, status_code=503)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(ws_router, prefix="/api/v1")
app.include_router(invites_router, prefix="/api/v1")
app.include_router(svc_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(servers_router, prefix="/api/v1")
app.include_router(ingest_router, prefix="/api/v1")
app.include_router(dash_router, prefix="/api/v1")
app.include_router(ws_rt_router, prefix="/api/v1")
app.include_router(inc_router, prefix="/api/v1")
app.include_router(alerts_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(sp_router, prefix="/api/v1")
app.include_router(public_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
