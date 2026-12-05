"""SentinelOps demo service — a tiny FastAPI app with controlled failure modes.

Purpose: let the team trigger controlled incidents (slow responses, 500s,
outages) WITHOUT touching external systems. Run it locally, point a
SentinelOps service check at it, and watch incidents appear.

Endpoints:
  GET  /ok      -> 200 immediately            {"status": "ok"}
  GET  /slow    -> 200 after ~2 s             {"status": "ok", "delay_seconds": 2}
  GET  /error   -> 500                         {"detail": "simulated error"}
  GET  /flaky   -> 200 normally; ?fail=1 -> 500 (deterministic — no randomness,
                   so tests and demos are reproducible)
  GET  /down    -> 503 while toggled down, else 200
  POST /admin/toggle-down  {"down": bool} -> {"down": bool}
                   LOCAL-ONLY: bind 127.0.0.1 only (see README) and never
                   expose this app publicly; the toggle has no auth by design.
  GET  /health  -> 200                        {"status": "ok", "service": "sentinelops-demo"}

Run: ``uvicorn main:app --host 127.0.0.1 --port 8001`` (from this directory).
"""

from __future__ import annotations

import asyncio

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictBool

app = FastAPI(title="SentinelOps Demo Service", version="0.1.0")

# In-memory toggle only; restarting the service resets it to "up".
_down: bool = False


class ToggleDown(BaseModel):
    down: StrictBool


@app.get("/ok")
def ok() -> dict:
    return {"status": "ok"}


@app.get("/slow")
async def slow() -> dict:
    await asyncio.sleep(2)
    return {"status": "ok", "delay_seconds": 2}


@app.get("/error")
def error() -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": "simulated error"})


@app.get("/flaky")
def flaky(fail: int = 0) -> JSONResponse:
    """Deterministic flakiness: ?fail=1 -> 500, anything else -> 200."""
    if fail == 1:
        return JSONResponse(status_code=500, content={"detail": "simulated flaky failure"})
    return JSONResponse(status_code=200, content={"status": "ok", "fail": fail})


@app.get("/down")
def down() -> JSONResponse:
    if _down:
        return JSONResponse(status_code=503, content={"detail": "service is down (toggled)"})
    return JSONResponse(status_code=200, content={"status": "ok"})


@app.post("/admin/toggle-down")
def toggle_down(body: ToggleDown) -> dict:
    global _down
    _down = bool(body.down)
    return {"down": _down}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "sentinelops-demo"}
