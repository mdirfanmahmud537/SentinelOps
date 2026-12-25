import uuid

from tests.conftest import auth_headers, register


def _viewer_workspace(client):
    # owner creates workspace, invites viewer via direct DB? Use API: owner creates second ws, then invite flow needs token; simpler: register viewer, owner invites via API
    owner=register(client, email="owner@test.com", name="Owner")
    viewer=register(client, email="viewer@test.com", name="Viewer")
    wid=owner["workspace"]["id"]
    r=client.post(f"/api/v1/workspaces/{wid}/invites", json={"email":"viewer@test.com","role":"viewer"}, headers=auth_headers(owner["access_token"]))
    assert r.status_code==201, r.text
    tok=r.json()["token"]
    r2=client.post(f"/api/v1/invites/{tok}/accept", headers=auth_headers(viewer["access_token"]))
    assert r2.status_code==200, r2.text
    return owner, viewer, wid
def test_viewer_cannot_create_service(client):
    _owner, viewer, wid=_viewer_workspace(client)
    r=client.post(f"/api/v1/workspaces/{wid}/services", json={"name":"x","type":"website","url":"https://example.com"}, headers=auth_headers(viewer["access_token"]))
    assert r.status_code==403, r.text
def test_cross_workspace_403(client):
    _owner, _viewer, wid=_viewer_workspace(client)
    other=register(client, email="other@test.com", name="Other")
    r=client.get(f"/api/v1/workspaces/{wid}/services", headers=auth_headers(other["access_token"]))
    assert r.status_code==403
def test_ssrf_private_ip_rejected(client, user1, ws1):
    wid=ws1["id"]
    for url in ["http://127.0.0.1/admin","http://10.0.0.5/","http://169.254.169.254/latest/meta-data/","http://192.168.1.1/","ftp://example.com/"]:
        r=client.post(f"/api/v1/workspaces/{wid}/services", json={"name":"bad","type":"website","url":url}, headers=auth_headers(user1["access_token"]))
        assert r.status_code in (400,422), (url, r.status_code, r.text)
def test_ssrf_redirect_rejected(client, user1, ws1, db):
    # checker redirect validation: create service directly in DB pointing at local redirect server, then manual check should mark down with redirect error
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from app.models import Service
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302); self.send_header("Location","http://169.254.169.254/latest/meta-data/"); self.end_headers()
        def log_message(self,*a): pass
    srv=HTTPServer(("127.0.0.1",0), H); port=srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    s=Service(workspace_id=uuid.UUID(ws1["id"]), name="redir", type="website", url=f"http://127.0.0.1:{port}/", interval_seconds=60, allow_private=True)
    db.add(s); db.commit()
    r=client.post(f"/api/v1/workspaces/{ws1['id']}/services/{s.id}/check", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200, r.text
    assert r.json()["status"]=="down" and "Redirect" in (r.json().get("error") or "")
    srv.shutdown()

def test_allow_private_owner_can_monitor_localhost(client, user1, ws1):
    wid = ws1["id"]
    r = client.post(f"/api/v1/workspaces/{wid}/services",
                    json={"name": "local", "type": "website", "url": "http://127.0.0.1:8001/ok",
                          "allow_private": True},
                    headers=auth_headers(user1["access_token"]))
    assert r.status_code == 201, r.text
    assert r.json()["allow_private"] is True

def test_allow_private_engineer_forbidden(client, user1, ws1):
    owner, _viewer, wid = _viewer_workspace(client)
    # invite an engineer the same way, then try allow_private
    eng = register(client, email="eng@test.com", name="Eng")
    r = client.post(f"/api/v1/workspaces/{wid}/invites", json={"email": "eng@test.com", "role": "engineer"},
                    headers=auth_headers(owner["access_token"]))
    assert r.status_code == 201, r.text
    tok = r.json()["token"]
    r2 = client.post(f"/api/v1/invites/{tok}/accept", headers=auth_headers(eng["access_token"]))
    assert r2.status_code == 200, r2.text
    r = client.post(f"/api/v1/workspaces/{wid}/services",
                    json={"name": "local", "type": "website", "url": "http://127.0.0.1:8001/ok",
                          "allow_private": True},
                    headers=auth_headers(eng["access_token"]))
    assert r.status_code == 403, r.text

def test_allow_private_still_blocks_metadata_ip(client, user1, ws1):
    wid = ws1["id"]
    r = client.post(f"/api/v1/workspaces/{wid}/services",
                    json={"name": "meta", "type": "website",
                          "url": "http://169.254.169.254/latest/meta-data/",
                          "allow_private": True},
                    headers=auth_headers(user1["access_token"]))
    assert r.status_code in (400, 422), r.text

def test_allow_private_local_check_succeeds(client, user1, ws1, db):
    # service with allow_private pointing at a real local HTTP server returns up
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from app.models import Service
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H); port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    s = Service(workspace_id=uuid.UUID(ws1["id"]), name="local-ok", type="website",
                url=f"http://127.0.0.1:{port}/", interval_seconds=60, allow_private=True)
    db.add(s); db.commit()
    r = client.post(f"/api/v1/workspaces/{ws1['id']}/services/{s.id}/check",
                    headers=auth_headers(user1["access_token"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "up", r.text
    srv.shutdown()
