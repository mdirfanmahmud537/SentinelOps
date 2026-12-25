"""Regression tests for the 2026-12-26 backend audit fixes."""
import uuid

import pytest
from fastapi import HTTPException

from tests.conftest import auth_headers, register


def _invite(client, owner, wid, email, role):
    r = client.post(f"/api/v1/workspaces/{wid}/invites",
                    json={"email": email, "role": role},
                    headers=auth_headers(owner["access_token"]))
    assert r.status_code == 201, r.text
    return r.json()["token"]


def _member(client, owner, wid, email, role, name="Member"):
    user = register(client, email=email, name=name)
    tok = _invite(client, owner, wid, email, role)
    r = client.post(f"/api/v1/invites/{tok}/accept",
                    headers=auth_headers(user["access_token"]))
    assert r.status_code == 200, r.text
    return user


def test_admin_cannot_invite_owner(client, user1, ws1):
    wid = ws1["id"]
    admin = _member(client, user1, wid, "admin1@test.com", "admin")
    r = client.post(f"/api/v1/workspaces/{wid}/invites",
                    json={"email": "evil@test.com", "role": "owner"},
                    headers=auth_headers(admin["access_token"]))
    assert r.status_code == 403, r.text


def test_email_case_insensitive(client):
    register(client, email="Case@Test.com")
    dup = client.post("/api/v1/auth/register",
                      json={"email": "case@test.com", "password": "password123", "full_name": "Dup"})
    assert dup.status_code == 400, dup.text
    login = client.post("/api/v1/auth/login",
                        json={"email": "CASE@test.com", "password": "password123"})
    assert login.status_code == 200, login.text


def test_ssrf_mapped_metadata_and_credentials_blocked():
    from app.services.ssrf import validate_url
    for url in ("http://[::ffff:169.254.169.254]/latest/meta-data/",
                "http://user:pass@example.com/",
                "http://example.com:99999/"):
        with pytest.raises(HTTPException):
            validate_url(url, allow_private=True)


def test_engineer_cannot_retarget_allow_private_service(client, user1, ws1):
    wid = ws1["id"]
    r = client.post(f"/api/v1/workspaces/{wid}/services",
                    json={"name": "local", "type": "website",
                          "url": "http://127.0.0.1:8001/ok", "allow_private": True},
                    headers=auth_headers(user1["access_token"]))
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    eng = _member(client, user1, wid, "eng2@test.com", "engineer")
    r = client.patch(f"/api/v1/workspaces/{wid}/services/{sid}",
                     json={"url": "http://10.0.0.5/admin"},
                     headers=auth_headers(eng["access_token"]))
    assert r.status_code == 403, r.text
    # Renaming is still fine for an engineer.
    r = client.patch(f"/api/v1/workspaces/{wid}/services/{sid}",
                     json={"name": "renamed"},
                     headers=auth_headers(eng["access_token"]))
    assert r.status_code == 200, r.text


def test_status_page_patch_validates_slug_and_services(client, user1, ws1):
    wid = ws1["id"]
    h = auth_headers(user1["access_token"])
    a = client.post(f"/api/v1/workspaces/{wid}/status-pages",
                    json={"slug": "page-audit-a", "title": "A", "service_ids": []}, headers=h)
    b = client.post(f"/api/v1/workspaces/{wid}/status-pages",
                    json={"slug": "page-audit-b", "title": "B", "service_ids": []}, headers=h)
    assert a.status_code == b.status_code == 201
    pid = b.json()["id"]
    r = client.patch(f"/api/v1/workspaces/{wid}/status-pages/{pid}",
                     json={"slug": "page-audit-a"}, headers=h)
    assert r.status_code == 400, r.text
    r = client.patch(f"/api/v1/workspaces/{wid}/status-pages/{pid}",
                     json={"service_ids": [str(uuid.uuid4())]}, headers=h)
    assert r.status_code == 400, r.text


def test_alert_rule_foreign_service_rejected(client, user1, ws1):
    wid = ws1["id"]
    other = register(client, email="other2@test.com", name="Other")
    owid = other["workspace"]["id"]
    r = client.post(f"/api/v1/workspaces/{owid}/services",
                    json={"name": "x", "type": "website", "url": "https://93.184.216.34"},
                    headers=auth_headers(other["access_token"]))
    assert r.status_code == 201, r.text
    foreign_sid = r.json()["id"]
    r = client.post(f"/api/v1/workspaces/{wid}/alert-rules",
                    json={"name": "r", "metric": "response_time", "operator": "gt",
                          "threshold": 100, "service_id": foreign_sid},
                    headers=auth_headers(user1["access_token"]))
    assert r.status_code == 400, r.text


def test_incident_assign_and_query_validation(client, user1, ws1, db):
    from app.models import Incident
    wid = ws1["id"]
    inc = Incident(workspace_id=uuid.UUID(wid), title="t", status="resolved", reason="down")
    db.add(inc); db.commit()
    h = auth_headers(user1["access_token"])
    r = client.post(f"/api/v1/workspaces/{wid}/incidents/{inc.id}/assign",
                    json={"user_id": str(uuid.uuid4())}, headers=h)
    assert r.status_code == 400, r.text
    r = client.get(f"/api/v1/workspaces/{wid}/incidents?service_id=not-a-uuid", headers=h)
    assert r.status_code == 400, r.text
    # Acknowledging a resolved incident is a state-machine violation.
    r = client.post(f"/api/v1/workspaces/{wid}/incidents/{inc.id}/acknowledge", headers=h)
    assert r.status_code == 409, r.text


def test_agent_ingest_validation_and_scoped_route(client, user1, ws1):
    wid = ws1["id"]
    h = auth_headers(user1["access_token"])
    r = client.post(f"/api/v1/workspaces/{wid}/agents", json={"name": "h1"}, headers=h)
    key = r.json()["api_key"]
    bad = client.post("/api/v1/agents/ingest",
                      json={"hostname": "h1", "cpu_percent": "lots"},
                      headers={"X-Agent-Key": key})
    assert bad.status_code == 400, bad.text
    # Workspace-scoped route the agent builds when AGENT_WORKSPACE_ID is set.
    r2 = client.post(f"/api/v1/workspaces/{wid}/agents", json={"name": "h2"}, headers=h)
    key2 = r2.json()["api_key"]
    ok = client.post(f"/api/v1/workspaces/{wid}/agents/ingest",
                     json={"hostname": "h2", "cpu_percent": 10},
                     headers={"X-Agent-Key": key2})
    assert ok.status_code == 200, ok.text
    r3 = client.post(f"/api/v1/workspaces/{wid}/agents", json={"name": "h3"}, headers=h)
    key3 = r3.json()["api_key"]
    wrong = client.post(f"/api/v1/workspaces/{uuid.uuid4()}/agents/ingest",
                        json={"hostname": "h3", "cpu_percent": 10},
                        headers={"X-Agent-Key": key3})
    assert wrong.status_code == 401, wrong.text


def test_public_status_only_page_incidents(client, user1, ws1, db):
    from app.models import Incident, Service
    wid = ws1["id"]
    svc = Service(workspace_id=uuid.UUID(wid), name="private-svc", type="website",
                  url="https://93.184.216.34", interval_seconds=60)
    db.add(svc); db.flush()
    db.add(Incident(workspace_id=uuid.UUID(wid), service_id=svc.id,
                    title="secret internal outage", status="detected", reason="down"))
    db.commit()
    r = client.post(f"/api/v1/workspaces/{wid}/status-pages",
                    json={"slug": "page-audit-public", "title": "Pub", "service_ids": []},
                    headers=auth_headers(user1["access_token"]))
    assert r.status_code == 201, r.text
    pub = client.get("/api/v1/public/status/page-audit-public")
    assert pub.status_code == 200
    assert "secret internal outage" not in pub.text


def test_dashboard_hides_audit_activity_from_viewer(client, user1, ws1):
    wid = ws1["id"]
    viewer = _member(client, user1, wid, "viewer2@test.com", "viewer")
    r = client.get(f"/api/v1/workspaces/{wid}/dashboard",
                   headers=auth_headers(viewer["access_token"]))
    assert r.status_code == 200, r.text
    assert r.json()["recent_activity"] == []
