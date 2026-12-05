import asyncio, logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.core.config import settings
from app.core.broadcast import broadcaster
from app.db import SessionLocal
from app.api.v1.auth import router as auth_router
from app.api.v1.workspaces import router as ws_router, invites_router
from app.api.v1.services import router as svc_router
from app.api.v1.agents import router as agent_router, servers_router, ingest_router
from app.api.v1.dashboard import router as dash_router, ws_router as ws_rt_router
from app.api.v1.incidents import router as inc_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.ai import router as ai_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.status_pages import router as sp_router, public_router
from app.api.v1.admin import router as admin_router
logging.basicConfig(level=logging.INFO)
@asynccontextmanager
async def lifespan(app):
    broadcaster.register_loop(asyncio.get_running_loop())
    try:
        from app.monitoring.scheduler import start_scheduler
        start_scheduler()
    except Exception as e:
        logging.getLogger(__name__).warning("scheduler start failed: %s", e)
    yield
    try:
        from app.monitoring.scheduler import stop_scheduler
        stop_scheduler()
    except Exception: pass
app=FastAPI(title="SentinelOps", version=settings.VERSION, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.FRONTEND_URL, "http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
@app.get("/health")
def health():
    try:
        db=SessionLocal(); db.execute(text("SELECT 1")); db.close(); db_ok="ok"
    except Exception: db_ok="error"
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
