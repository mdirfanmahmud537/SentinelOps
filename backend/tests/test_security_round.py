from types import SimpleNamespace
from app.core.rate_limit import client_ip

def req(peer, xff=None):
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers={"x-forwarded-for": xff} if xff else {})

def test_xff_ignored_from_public_peer():
    assert client_ip(req("203.0.113.9", "1.2.3.4")) == "203.0.113.9"

def test_xff_honoured_behind_private_proxy():
    assert client_ip(req("10.0.0.5", "198.51.100.7, 10.0.0.1")) == "198.51.100.7"

def test_xff_spoofed_prefix_skipped():
    # attacker prepends fake IP; rightmost untrusted is real client
    assert client_ip(req("10.0.0.5", "1.1.1.1, 198.51.100.7")) == "198.51.100.7"

def test_malformed_xff_falls_back():
    assert client_ip(req("10.0.0.5", "not-an-ip")) == "10.0.0.5"

def test_ws_token_not_in_url_first_message_auth(client, user1):
    wid = user1["workspace"]["id"]
    with client.websocket_connect("/api/v1/ws") as ws:
        ws.send_json({"type": "auth", "token": user1["access_token"], "workspace_id": wid})
        ws.send_text("ping")  # accepted: no close raised

def test_ws_bad_token_closed(client, user1):
    import pytest
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws?token=" + user1["access_token"]) as ws:
            ws.send_json({"type": "auth", "token": "bad", "workspace_id": user1["workspace"]["id"]})
            ws.receive_text()
