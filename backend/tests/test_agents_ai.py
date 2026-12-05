import time
import uuid

from tests.conftest import auth_headers


def test_agent_ingest(client, user1, ws1):
    wid=ws1["id"]
    r=client.post(f"/api/v1/workspaces/{wid}/agents", json={"name":"host1"}, headers=auth_headers(user1["access_token"]))
    assert r.status_code==201, r.text; key=r.json()["api_key"]; aid=r.json()["agent"]["id"]
    bad=client.post("/api/v1/agents/ingest", json={"hostname":"h"}, headers={"X-Agent-Key":"bad"})
    assert bad.status_code==401
    good=client.post("/api/v1/agents/ingest", json={"hostname":"host1","os_info":"linux","cpu_percent":10.0,"memory_percent":20.0,"disk_percent":30.0,"net_rx_bps":100,"net_tx_bps":200}, headers={"X-Agent-Key":key})
    assert good.status_code==200, good.text
    # rate limit second immediate call
    again=client.post("/api/v1/agents/ingest", json={"hostname":"host1"}, headers={"X-Agent-Key":key})
    assert again.status_code==429
    time.sleep(5.1)
    r2=client.get(f"/api/v1/workspaces/{wid}/agents/{aid}/metrics", headers=auth_headers(user1["access_token"]))
    assert r2.status_code==200 and len(r2.json()["points"])>=1
def test_ai_zscore_and_insufficient(client, user1, ws1, db):
    from app.ai_engine.engine import analyze_series
    from app.models import HealthCheck, Service
    # spike flagged
    vals=[100.0]*20+[5000.0]
    res=analyze_series(vals)
    assert res["observed"]["anomalies"], res
    # insufficient data path (<50 for isolation forest)
    assert res["data_sufficient"] is False
    # API analyze with few samples
    s=Service(workspace_id=uuid.UUID(ws1["id"]), name="ai-svc", type="website", url="http://127.0.0.1:9/", interval_seconds=60)
    db.add(s); db.commit()
    for v in [100.0,101.0,99.0,102.0,5000.0]:
        db.add(HealthCheck(service_id=s.id, workspace_id=s.workspace_id, status="up", response_time_ms=v))
    db.commit()
    r=client.post(f"/api/v1/workspaces/{ws1['id']}/services/{s.id}/analyze", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200, r.text
    assert "observed" in r.json() and "inferred_causes" in r.json()
    assert r.json()["data_sufficient"] is False
def test_dashboard_and_status_page(client, user1, ws1):
    wid=ws1["id"]
    r=client.get(f"/api/v1/workspaces/{wid}/dashboard", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200 and "services_total" in r.json()
    r=client.post(f"/api/v1/workspaces/{wid}/status-pages", json={"slug":"test-page-xyz","title":"Status","service_ids":[]}, headers=auth_headers(user1["access_token"]))
    assert r.status_code==201, r.text
    pub=client.get("/api/v1/public/status/test-page-xyz")
    assert pub.status_code==200 and "url" not in str(pub.json()).lower()
    assert pub.json()["overall"]=="operational"
