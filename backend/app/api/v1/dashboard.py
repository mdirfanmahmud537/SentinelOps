import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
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
    checks=db.query(HealthCheck).filter(HealthCheck.workspace_id==wid, HealthCheck.checked_at>=since30).all()
    uptime=(sum(1 for c in checks if c.status=="up")/len(checks)*100) if checks else None
    vals=[c.response_time_ms for c in checks if c.response_time_ms is not None]
    avg=sum(vals)/len(vals) if vals else None
    agents=db.query(Agent).filter_by(workspace_id=wid).all()
    online=sum(1 for a in agents if a.status=="online")
    cpu_vals=[]; mem_vals=[]; disk_vals=[]
    for a in agents:
        for metric, lst in [("cpu",cpu_vals),("memory",mem_vals),("disk",disk_vals)]:
            r=db.query(MetricRecord).filter(MetricRecord.agent_id==a.id, MetricRecord.metric==metric).order_by(MetricRecord.recorded_at.desc()).first()
            if r: lst.append(r.value)
    return {"services_total":total,"services_up":up,"services_down":down,"services_degraded":deg,"incidents_active":active,"incidents_resolved_30d":resolved30,"uptime_30d_pct":uptime,"avg_response_ms":avg,"hosts":{"online":online,"total":len(agents),"cpu_avg":(sum(cpu_vals)/len(cpu_vals) if cpu_vals else None),"memory_avg":(sum(mem_vals)/len(mem_vals) if mem_vals else None),"disk_max":(max(disk_vals) if disk_vals else None)},"recent_alerts":[notif_out(n) for n in db.query(Notification).filter_by(workspace_id=wid).order_by(Notification.created_at.desc()).limit(10).all()],"recent_activity":[audit_out(a) for a in db.query(AuditLog).filter_by(workspace_id=wid).order_by(AuditLog.created_at.desc()).limit(10).all()],"recent_incidents":[incident_out(i) for i in db.query(Incident).filter_by(workspace_id=wid).order_by(Incident.detected_at.desc()).limit(10).all()]}
@router.get("/timeseries")
def timeseries(wid: uuid.UUID, metric: str=Query("response_time"), range: str=Query("24h"), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; days=1 if range=="24h" else 7
    since=datetime.now(UTC)-timedelta(days=days)
    if metric=="response_time":
        recs=db.query(HealthCheck).filter(HealthCheck.workspace_id==wid, HealthCheck.checked_at>=since).order_by(HealthCheck.checked_at).all()
        return {"points":[{"t":c.checked_at.isoformat().replace("+00:00","Z"),"value":c.response_time_ms} for c in recs if c.response_time_ms is not None]}
    recs=db.query(MetricRecord).filter(MetricRecord.workspace_id==wid, MetricRecord.metric==metric, MetricRecord.recorded_at>=since).order_by(MetricRecord.recorded_at).all()
    return {"points":[{"t":r.recorded_at.isoformat().replace("+00:00","Z"),"value":r.value} for r in recs]}

ws_router=APIRouter(tags=["ws"])
@ws_router.websocket("/ws")
async def ws_endpoint(websocket: WebSocket, token: str="", workspace_id: str=""):
    try: payload=decode_token(token)
    except jwt.PyJWTError: await websocket.close(code=1008); return
    if payload.get("type")!="access": await websocket.close(code=1008); return
    # membership check
    db=SessionLocal()
    try:
        from app.models import WorkspaceMember
        mem=db.query(WorkspaceMember).filter_by(workspace_id=uuid.UUID(workspace_id), user_id=uuid.UUID(payload["sub"])).first()
        if not mem: await websocket.close(code=1008); return
    except (ValueError, SQLAlchemyError): await websocket.close(code=1008); return
    finally: db.close()
    await broadcaster.connect(websocket, workspace_id)
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect: broadcaster.disconnect(websocket, workspace_id)
    except Exception:  # noqa: BLE001 - any receive-loop error must just disconnect the socket
        broadcaster.disconnect(websocket, workspace_id)
