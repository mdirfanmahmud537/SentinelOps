import uuid, secrets
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app.core.deps import member_ctx, require_role, audit, paginate
from app.core.encryption import hash_token
from app.core.rate_limit import check_agent_rate
from app.models import Agent, MetricRecord
from app.schemas import iso
from app.services.common import agent_out
router=APIRouter(prefix="/workspaces/{wid}/agents", tags=["agents"])
@router.post("", status_code=201)
def create_agent(wid: uuid.UUID, data: dict, ctx=Depends(require_role("admin"))):
    user,m,db=ctx; name=data.get("name") or "agent"
    key="sk-agent-"+secrets.token_urlsafe(32)
    a=Agent(workspace_id=wid, name=name, hostname=data.get("hostname"), os_info=data.get("os_info"), api_key_hash=hash_token(key))
    db.add(a); audit(db, wid, user.id, "agent.create", str(a.id), {"name":name}); db.commit(); db.refresh(a)
    return {"agent": agent_out(a), "api_key": key}
@router.get("")
def list_agents(wid: uuid.UUID, ctx=Depends(member_ctx)):
    user,m,db=ctx; return [agent_out(a) for a in db.query(Agent).filter_by(workspace_id=wid).all()]
@router.get("/{aid}")
def get_agent(wid: uuid.UUID, aid: uuid.UUID, ctx=Depends(member_ctx)):
    user,m,db=ctx; a=db.query(Agent).filter_by(id=aid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Agent not found")
    return agent_out(a)
@router.delete("/{aid}")
def delete_agent(wid: uuid.UUID, aid: uuid.UUID, ctx=Depends(require_role("admin"))):
    user,m,db=ctx; a=db.query(Agent).filter_by(id=aid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Agent not found")
    db.delete(a); audit(db, wid, user.id, "agent.delete", str(aid)); db.commit(); return {"ok": True}
@router.get("/{aid}/metrics")
def agent_metrics(wid: uuid.UUID, aid: uuid.UUID, range: str=Query("24h"), ctx=Depends(member_ctx)):
    user,m,db=ctx; a=db.query(Agent).filter_by(id=aid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Agent not found")
    days=1 if range=="24h" else 7
    since=datetime.now(timezone.utc)-timedelta(days=days)
    recs=db.query(MetricRecord).filter(MetricRecord.agent_id==aid, MetricRecord.recorded_at>=since).order_by(MetricRecord.recorded_at).all()
    by={}
    for r in recs:
        t=r.recorded_at.isoformat().replace("+00:00","Z"); d=by.setdefault(t, {}); d[r.metric]=r.value
        if r.extra: d.update(r.extra)
    points=[{"t":t, "cpu_percent":v.get("cpu"), "memory_percent":v.get("memory"), "disk_percent":v.get("disk"), "net_rx_bps":v.get("net_rx"), "net_tx_bps":v.get("net_tx")} for t,v in by.items()]
    latest=points[-1] if points else {}
    return {"points":points,"latest":latest}

servers_router=APIRouter(prefix="/workspaces/{wid}/servers", tags=["servers"])
@servers_router.get("")
def list_servers(wid: uuid.UUID, ctx=Depends(member_ctx)):
    user,m,db=ctx; out=[]
    for a in db.query(Agent).filter_by(workspace_id=wid).all():
        d=agent_out(a)
        latest=db.query(MetricRecord).filter_by(agent_id=a.id).order_by(MetricRecord.recorded_at.desc()).first()
        d["latest_metrics"]= {"metric":latest.metric,"value":latest.value} if latest else None
        out.append(d)
    return out

ingest_router=APIRouter(tags=["agents-ingest"])
@ingest_router.post("/agents/ingest")
def ingest(data: dict, x_agent_key: str=Header(None), db: Session=Depends(get_db)):
    if not x_agent_key: raise HTTPException(401,"Missing X-Agent-Key")
    check_agent_rate(x_agent_key)
    a=db.query(Agent).filter_by(api_key_hash=hash_token(x_agent_key)).first()
    if not a: raise HTTPException(401,"Invalid agent key")
    hostname=data.get("hostname")
    if hostname and a.hostname and hostname!=a.hostname: raise HTTPException(401,"Hostname mismatch")
    a.hostname=hostname or a.hostname; a.os_info=data.get("os_info") or a.os_info
    a.last_heartbeat_at=datetime.now(timezone.utc); a.status="online"
    now=datetime.now(timezone.utc)
    for metric, val in [("cpu", data.get("cpu_percent")),("memory", data.get("memory_percent")),("disk", data.get("disk_percent")),("net_rx", data.get("net_rx_bps")),("net_tx", data.get("net_tx_bps"))]:
        if val is not None:
            db.add(MetricRecord(workspace_id=a.workspace_id, agent_id=a.id, metric=metric, value=float(val), recorded_at=now, extra={"cpu_percent":data.get("cpu_percent"),"memory_percent":data.get("memory_percent"),"disk_percent":data.get("disk_percent"),"net_rx_bps":data.get("net_rx_bps"),"net_tx_bps":data.get("net_tx_bps"),"uptime_seconds":data.get("uptime_seconds")}))
    db.commit(); return {"ok": True}
