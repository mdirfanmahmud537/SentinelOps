import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

from tests.conftest import auth_headers


def _server(handler):
    srv=HTTPServer(("127.0.0.1",0), handler); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv
class OK(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers(); self.wfile.write(b'{"status":"ok"}')
    def log_message(self,*a): pass
class Fail(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(500); self.end_headers(); self.wfile.write(b"err")
    def log_message(self,*a): pass
def _mk_service(client, db, ws1, url, name="svc"):
    from app.models import Service
    # Local test server = private target: requires the admin allow_private
    # opt-in now that the checker re-validates the initial URL every check.
    s=Service(workspace_id=uuid.UUID(ws1["id"]), name=name, type="website", url=url, interval_seconds=60, allow_private=True)
    db.add(s); db.commit(); return s
def test_check_local_server_ok(client, user1, ws1, db):
    srv=_server(OK); s=_mk_service(client, db, ws1, f"http://127.0.0.1:{srv.server_address[1]}/")
    r=client.post(f"/api/v1/workspaces/{ws1['id']}/services/{s.id}/check", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200, r.text; assert r.json()["status"]=="up"; srv.shutdown()
def test_incident_dedup_and_auto_resolve(client, user1, ws1, db):
    srv=_server(Fail); s=_mk_service(client, db, ws1, f"http://127.0.0.1:{srv.server_address[1]}/", name="fail-svc")
    wid=ws1["id"]
    for _ in range(2):
        r=client.post(f"/api/v1/workspaces/{wid}/services/{s.id}/check", headers=auth_headers(user1["access_token"]))
        assert r.status_code==200
    r=client.get(f"/api/v1/workspaces/{wid}/incidents?service_id={s.id}", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200; items=r.json()["items"]
    # dedup: exactly one open incident for this service (down reason, since 500 is a 5xx server failure)
    assert len(items)==1, items
    iid=items[0]["id"]
    # recovery: point service at OK server by updating DB url, then check
    srv2=_server(OK); s.url=f"http://127.0.0.1:{srv2.server_address[1]}/"; db.commit()
    r=client.post(f"/api/v1/workspaces/{wid}/services/{s.id}/check", headers=auth_headers(user1["access_token"]))
    assert r.json()["status"]=="up"
    r=client.get(f"/api/v1/workspaces/{wid}/incidents/{iid}", headers=auth_headers(user1["access_token"]))
    assert r.json()["status"]=="resolved", r.json()
    srv.shutdown(); srv2.shutdown()
def test_pagination(client, user1, ws1):
    wid=ws1["id"]
    r=client.get(f"/api/v1/workspaces/{wid}/incidents?page=1&page_size=5", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200 and r.json()["page"]==1 and r.json()["page_size"]==5
