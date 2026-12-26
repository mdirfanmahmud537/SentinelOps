import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import case, func
from sqlalchemy.exc import SQLAlchemyError

from app.core.broadcast import broadcaster
from app.core.deps import member_ctx
from app.core.security import decode_token
from app.db import SessionLocal
from app.models import (
    Agent,
    AuditLog,
    HealthCheck,
    Incident,
    MetricRecord,
    Notification,
    Service,
)
from app.services.common import audit_out, incident_out, notif_out

router=APIRouter(prefix="/workspaces/{wid}/dashboard", tags=["dashboard"])
@router.get("")
def dashboard(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx
    svcs=db.query(Service).filter_by(workspace_id=wid).all()
    total=len(svcs); up=sum(1 for s in svcs if s.status=="up"); down=sum(1 for s in svcs if s.status=="down"); deg=sum(1 for s in svcs if s.status=="degraded")
    active=db.query(Incident).filter(Incident.workspace_id==wid, Incident.status.in_(["detected","acknowledged","investigating"])).count()
    since30=datetime.now(UTC)-timedelta(days=30)
    resolved30=db.query(Incident).filter(Incident.workspace_id==wid, Incident.status=="resolved", Incident.resolved_at>=since30).count()
    # Aggregate in SQL: loading 30 days of checks (up to ~86k rows/service at
    # a 30s interval) into Python on every dashboard hit did not scale.
    _total,_up,_avg=db.query(func.count(HealthCheck.id),
        func.sum(case((HealthCheck.status=="up",1),else_=0)),
        func.avg(HealthCheck.response_time_ms)).filter(
        HealthCheck.workspace_id==wid, HealthCheck.checked_at>=since30).one()
    uptime=((_up or 0)/_total*100) if _total else None
    avg=float(_avg) if _avg is not None else None
    agents=db.query(Agent).filter_by(workspace_id=wid).all()
    online=sum(1 for a in agents if a.status=="online")
    cpu_vals=[]; mem_vals=[]; disk_vals=[]
    if agents:
        # One query for the latest value per (agent, metric) instead of 3N.
        _latest=(db.query(MetricRecord.agent_id, MetricRecord.metric,
                          func.max(MetricRecord.recorded_at).label("mx"))
                 .filter(MetricRecord.agent_id.in_([a.id for a in agents]),
                         MetricRecord.metric.in_(["cpu","memory","disk"]))
                 .group_by(MetricRecord.agent_id, MetricRecord.metric).subquery())
        _rows=(db.query(MetricRecord).join(_latest,
                (MetricRecord.agent_id==_latest.c.agent_id)
                & (MetricRecord.metric==_latest.c.metric)
                & (MetricRecord.recorded_at==_latest.c.mx)).all())
        _seen=set()
        for r in _rows:
            if (r.agent_id, r.metric) in _seen: continue
            _seen.add((r.agent_id, r.metric))
            {"cpu":cpu_vals,"memory":mem_vals,"disk":disk_vals}[r.metric].append(r.value)
    return {"services_total":total,"services_up":up,"services_down":down,"services_degraded":deg,"incidents_active":active,"incidents_resolved_30d":resolved30,"uptime_30d_pct":uptime,"avg_response_ms":avg,"hosts":{"online":online,"total":len(agents),"cpu_avg":(sum(cpu_vals)/len(cpu_vals) if cpu_vals else None),"memory_avg":(sum(mem_vals)/len(mem_vals) if mem_vals else None),"disk_max":(max(disk_vals) if disk_vals else None)},"recent_alerts":[notif_out(n) for n in db.query(Notification).filter_by(workspace_id=wid).order_by(Notification.created_at.desc()).limit(10).all()],"recent_activity":([audit_out(a) for a in db.query(AuditLog).filter_by(workspace_id=wid).order_by(AuditLog.created_at.desc()).limit(10).all()] if _m.role in ("admin","owner") else []),"recent_incidents":[incident_out(i) for i in db.query(Incident).filter_by(workspace_id=wid).order_by(Incident.detected_at.desc()).limit(10).all()]}
@router.get("/timeseries")
def timeseries(wid: uuid.UUID, metric: str=Query("response_time"), range: str=Query("24h"), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; days=1 if range=="24h" else 7
    since=datetime.now(UTC)-timedelta(days=days)
    if metric=="response_time":
        recs=db.query(HealthCheck).filter(HealthCheck.workspace_id==wid, HealthCheck.checked_at>=since).order_by(HealthCheck.checked_at.desc()).limit(5000).all()[::-1]
        return {"points":[{"t":c.checked_at.isoformat().replace("+00:00","Z"),"value":c.response_time_ms} for c in recs if c.response_time_ms is not None]}
    recs=db.query(MetricRecord).filter(MetricRecord.workspace_id==wid, MetricRecord.metric==metric, MetricRecord.recorded_at>=since).order_by(MetricRecord.recorded_at.desc()).limit(5000).all()[::-1]
    return {"points":[{"t":r.recorded_at.isoformat().replace("+00:00","Z"),"value":r.value} for r in recs]}

ws_router=APIRouter(tags=["ws"])
@ws_router.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    # Token in first message, never URL (URLs leak into logs/history).
    await websocket.accept()
    try:
        raw=await asyncio.wait_for(websocket.receive_text(), timeout=5)
        msg=json.loads(raw); token=str(msg.get("token","")); workspace_id=str(msg.get("workspace_id",""))
        if msg.get("type")!="auth": raise ValueError
    except Exception:
        await websocket.close(code=1008); return
    try: payload=decode_token(token)
    except jwt.PyJWTError: await websocket.close(code=1008); return
    if payload.get("type")!="access": await websocket.close(code=1008); return
    # membership check
    db=SessionLocal()
    try:
        from app.models import WorkspaceMember
        mem=db.query(WorkspaceMember).filter_by(workspace_id=uuid.UUID(workspace_id), user_id=uuid.UUID(str(payload.get("sub","")))).first()
        if not mem: await websocket.close(code=1008); return
    except (ValueError, SQLAlchemyError): await websocket.close(code=1008); return
    finally: db.close()
    if not await broadcaster.connect(websocket, workspace_id): return
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect: broadcaster.disconnect(websocket, workspace_id)
    except Exception:  # noqa: BLE001 - any receive-loop error must just disconnect the socket
        broadcaster.disconnect(websocket, workspace_id)
