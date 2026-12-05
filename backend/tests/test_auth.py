from tests.conftest import auth_headers, register


def test_register_login_refresh_logout(client):
    d=register(client, email="auth1@test.com")
    assert d["access_token"] and d["refresh_token"] and d["workspace"]["id"]
    r=client.post("/api/v1/auth/login", json={"email":"auth1@test.com","password":"password123"})
    assert r.status_code==200, r.text
    rt=r.json()["refresh_token"]
    r2=client.post("/api/v1/auth/refresh", json={"refresh_token":rt})
    assert r2.status_code==200 and r2.json()["refresh_token"]!=rt
    # old refresh revoked
    r3=client.post("/api/v1/auth/refresh", json={"refresh_token":rt})
    assert r3.status_code==401
    r4=client.post("/api/v1/auth/logout", json={"refresh_token":r2.json()["refresh_token"]})
    assert r4.status_code==200 and r4.json()["ok"] is True
def test_wrong_password(client):
    register(client, email="auth2@test.com")
    r=client.post("/api/v1/auth/login", json={"email":"auth2@test.com","password":"wrongpass"})
    assert r.status_code==401
def test_forgot_no_enumeration(client):
    r=client.post("/api/v1/auth/forgot-password", json={"email":"nobody@test.com"})
    assert r.status_code==200 and r.json()=={"ok": True}
def test_me(client, user1):
    r=client.get("/api/v1/auth/me", headers=auth_headers(user1["access_token"]))
    assert r.status_code==200 and r.json()["user"]["email"]=="a@test.com"
def test_validation(client):
    r=client.post("/api/v1/auth/register", json={"email":"bad","password":"short","full_name":"x"})
    assert r.status_code==422
