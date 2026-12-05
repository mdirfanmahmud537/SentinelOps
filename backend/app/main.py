import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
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
app=FastAPI(title="SentinelOps", version=settings.VERSION, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.FRONTEND_URL, "http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
@app.get("/health")
def health():
    try:
        db=SessionLocal(); db.execute(text("SELECT 1")); db.close(); db_ok="ok"
    except SQLAlchemyError: db_ok="error"
    return {"status":"ok","db":db_ok,"version":settings.VERSION}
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
