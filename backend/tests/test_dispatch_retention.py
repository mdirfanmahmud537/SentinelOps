"""Alert channel dispatch, retention pruning, docs gating, headers."""
from datetime import UTC, datetime, timedelta

from app.core.encryption import encrypt_dict
from app.models import (HealthCheck, Notification, NotificationChannel,
                        RefreshToken, Service, User, Workspace)
from app.monitoring import scheduler
from app.notifications import evaluator


def _workspace(db):
    u = User(email="owner@test.com", password_hash="x", full_name="Owner")
    db.add(u)
    db.flush()
    w = Workspace(name="WS", settings_json={"retention_days": 30})
    db.add(w)
    db.flush()
    return u, w


def test_dispatch_email_and_telegram(db, monkeypatch):
    _u, w = _workspace(db)
    db.add(NotificationChannel(
        workspace_id=w.id, type="email",
        config_enc=encrypt_dict({"recipients": ["a@test.com", "bad", "b@test.com"]})))
    db.add(NotificationChannel(
        workspace_id=w.id, type="telegram",
        config_enc=encrypt_dict({"chat_id": "123", "bot_token": "tok"})))
    db.commit()
    sent = []
    monkeypatch.setattr(evaluator, "send_email",
                        lambda to, subj, body: sent.append(to) or True)
    tg = []
    monkeypatch.setattr(evaluator, "_send_telegram",
                        lambda chat, tok, text: tg.append((chat, tok)) or True)
    n = evaluator.dispatch_channels(db, w.id, "Alert: x", "body", severity="high")
    db.commit()
    assert n == 2
    assert sent == ["a@test.com"] or set(sent) <= {"a@test.com", "b@test.com"}
    assert tg == [("123", "tok")]
    channels = sorted(x.channel for x in db.query(Notification).all())
    assert channels == ["email", "telegram"]


def test_dispatch_failure_never_raises(db, monkeypatch):
    _u, w = _workspace(db)
    db.add(NotificationChannel(
        workspace_id=w.id, type="email",
        config_enc=encrypt_dict({"email": "a@test.com"})))
    db.commit()

    def boom(*a, **k):
        raise RuntimeError("smtp down")

    monkeypatch.setattr(evaluator, "send_email", boom)
    assert evaluator.dispatch_channels(db, w.id, "t", "b") == 0


def test_retention_prune(db, monkeypatch):
    u, w = _workspace(db)
    svc = Service(workspace_id=w.id, name="s", url="https://example.com")
    db.add(svc)
    db.flush()
    old = datetime.now(UTC) - timedelta(days=40)
    new = datetime.now(UTC) - timedelta(days=1)
    db.add(HealthCheck(workspace_id=w.id, service_id=svc.id, status="up",
                       checked_at=old))
    db.add(HealthCheck(workspace_id=w.id, service_id=svc.id, status="up",
                       checked_at=new))
    db.add(RefreshToken(user_id=u.id, token_hash="h",
                        expires_at=datetime.now(UTC) - timedelta(days=1)))
    db.commit()
    monkeypatch.setattr(scheduler, "SessionLocal", lambda: db)
    # prune commits/closes the session it is given; use a fresh check after.
    removed = scheduler.prune_old_data()
    assert removed >= 2
    remaining = db.query(HealthCheck).all()
    assert len(remaining) == 1
    assert db.query(RefreshToken).count() == 0


def test_docs_disabled_by_default_and_security_headers(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    r = client.get("/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
