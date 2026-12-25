import math
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import audit, member_ctx, require_role
from app.core.encryption import hash_token
from app.core.rate_limit import check_agent_rate
from app.db import get_db
from app.models import Agent, MetricRecord
from app.services.common import agent_out

router=APIRouter(prefix="/workspaces/{wid}/agents", tags=["agents"])
def _clean_str(v, field, max_len=255):
    if v is None: return None
    if not isinstance(v, str) or len(v) > max_len:
        raise HTTPException(400, f"{field} must be a string of at most {max_len} chars")
    return v
@router.post("", status_code=201)
def create_agent(wid: uuid.UUID, data: dict, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx
    name=_clean_str(data.get("name"), "name") or "agent"
    hostname=_clean_str(data.get("hostname"), "hostname")
    os_info=_clean_str(data.get("os_info"), "os_info")
    key="sk-agent-"+secrets.token_urlsafe(32)
    a=Agent(workspace_id=wid, name=name, hostname=hostname, os_info=os_info, api_key_hash=hash_token(key))
    db.add(a); audit(db, wid, user.id, "agent.create", str(a.id), {"name":name}); db.commit(); db.refresh(a)
    return {"agent": agent_out(a), "api_key": key}
@router.get("")
def list_agents(wid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; return [agent_out(a) for a in db.query(Agent).filter_by(workspace_id=wid).all()]
@router.get("/{aid}")
def get_agent(wid: uuid.UUID, aid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; a=db.query(Agent).filter_by(id=aid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Agent not found")
    return agent_out(a)
@router.delete("/{aid}")
def delete_agent(wid: uuid.UUID, aid: uuid.UUID, ctx=Depends(require_role("admin"))):
    user,_m,db=ctx; a=db.query(Agent).filter_by(id=aid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Agent not found")
    db.delete(a); audit(db, wid, user.id, "agent.delete", str(aid)); db.commit(); return {"ok": True}
@router.get("/{aid}/metrics")
def agent_metrics(wid: uuid.UUID, aid: uuid.UUID, range: str=Query("24h"), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; a=db.query(Agent).filter_by(id=aid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Agent not found")
    days=1 if range=="24h" else 7
    since=datetime.now(UTC)-timedelta(days=days)
    recs=db.query(MetricRecord).filter(MetricRecord.agent_id==aid, MetricRecord.recorded_at>=since).order_by(MetricRecord.recorded_at.desc()).limit(10000).all()[::-1]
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
    _user,_m,db=ctx; out=[]
    for a in db.query(Agent).filter_by(workspace_id=wid).all():
        d=agent_out(a)
        latest=db.query(MetricRecord).filter_by(agent_id=a.id).order_by(MetricRecord.recorded_at.desc()).first()
        d["latest_metrics"]= {"metric":latest.metric,"value":latest.value} if latest else None
        out.append(d)
    return out

ingest_router=APIRouter(tags=["agents-ingest"])
def _metric_value(data, field, lo=None, hi=None):
    val=data.get(field)
    if val is None: return None
    # bool is an int subclass; NaN/Infinity would poison aggregates and
    # break JSON serialisation of dashboard responses.
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
        raise HTTPException(400, f"{field} must be a finite number")
    if lo is not None and val < lo: raise HTTPException(400, f"{field} out of range")
    if hi is not None and val > hi: raise HTTPException(400, f"{field} out of range")
    return float(val)
def _ingest(data, x_agent_key, db, wid=None):
    if not isinstance(data, dict): raise HTTPException(400,"JSON object required")
    if not x_agent_key: raise HTTPException(401,"Missing X-Agent-Key")
    check_agent_rate(x_agent_key)
    a=db.query(Agent).filter_by(api_key_hash=hash_token(x_agent_key)).first()
    if not a: raise HTTPException(401,"Invalid agent key")
    if wid is not None and str(a.workspace_id)!=str(wid):
        raise HTTPException(401,"Invalid agent key")
    hostname=_clean_str(data.get("hostname"), "hostname")
    os_info=_clean_str(data.get("os_info"), "os_info")
    if hostname and a.hostname and hostname!=a.hostname: raise HTTPException(401,"Hostname mismatch")
    values=[("cpu", _metric_value(data,"cpu_percent",0,100)),
            ("memory", _metric_value(data,"memory_percent",0,100)),
            ("disk", _metric_value(data,"disk_percent",0,100)),
            ("net_rx", _metric_value(data,"net_rx_bps",0)),
            ("net_tx", _metric_value(data,"net_tx_bps",0))]
    uptime=_metric_value(data,"uptime_seconds",0)
    a.hostname=hostname or a.hostname; a.os_info=os_info or a.os_info
    a.last_heartbeat_at=datetime.now(UTC); a.status="online"
    now=datetime.now(UTC)
    extra={"cpu_percent":data.get("cpu_percent"),"memory_percent":data.get("memory_percent"),"disk_percent":data.get("disk_percent"),"net_rx_bps":data.get("net_rx_bps"),"net_tx_bps":data.get("net_tx_bps"),"uptime_seconds":uptime}
    first=True
    for metric, val in values:
        if val is not None:
            # Store the shared `extra` blob once, not duplicated on all
            # five metric rows of every heartbeat.
            db.add(MetricRecord(workspace_id=a.workspace_id, agent_id=a.id, metric=metric, value=val, recorded_at=now, extra=extra if first else {}))
            first=False
    db.commit(); return {"ok": True}
@ingest_router.post("/agents/ingest")
def ingest(data: dict, x_agent_key: str=Header(None), db: Session=Depends(get_db)):
    return _ingest(data, x_agent_key, db)
# The agent builds this workspace-scoped URL when AGENT_WORKSPACE_ID is set;
# the route did not exist, so such agents heartbeat into a permanent 404.
@router.post("/ingest")
def ingest_scoped(wid: uuid.UUID, data: dict, x_agent_key: str=Header(None), db: Session=Depends(get_db)):
    return _ingest(data, x_agent_key, db, wid=wid)
