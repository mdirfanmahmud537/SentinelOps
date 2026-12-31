import logging
from datetime import UTC, datetime

import httpx

from app.core.config import settings
from app.core.encryption import decrypt_dict
from app.models import AlertRule, Notification, NotificationChannel
from app.services.mail import send_email

log = logging.getLogger(__name__)

# Caps so one misconfigured workspace cannot turn a check tick into a
# mail/Telegram flood; alert-rule cooldowns already limit frequency.
_MAX_CHANNELS = 10
_MAX_RECIPIENTS = 10


def _cmp(value, operator, threshold):
    return {"gt": value > threshold, "lt": value < threshold,
            "gte": value >= threshold, "lte": value <= threshold,
            "eq": value == threshold}.get(operator, False)


def _send_telegram(chat_id, bot_token, text):
    if not chat_id or not bot_token:
        return False
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": text[:4000]},
            timeout=10,
        )
        if r.status_code >= 400:
            log.warning("Telegram send failed: %s", r.status_code)
            return False
        return True
    except httpx.HTTPError as e:
        log.warning("Telegram send failed: %s", e)
        return False


def dispatch_channels(db, workspace_id, title, body, severity="medium",
                      service_id=None, incident_id=None):
    """Best-effort delivery to the workspace's email/Telegram channels.

    Channel config (encrypted at rest) shapes:
      email:    {"email": "a@b.c"} or {"recipients": ["a@b.c", ...]}
      telegram: {"chat_id": "...", "bot_token": optional per-channel token}
                (falls back to the TELEGRAM_BOT_TOKEN setting)
    A Notification row is recorded per channel actually delivered to.
    Never raises: alerting must not break the monitoring check that fired it.
    Returns the number of channels delivered to.
    """
    delivered = 0
    try:
        channels = (db.query(NotificationChannel)
                    .filter_by(workspace_id=workspace_id)
                    .limit(_MAX_CHANNELS).all())
    except Exception:  # noqa: BLE001 - dispatch is best-effort
        log.exception("alert channel lookup failed")
        return 0
    for ch in channels:
        try:
            cfg = decrypt_dict(ch.config_enc)
            ok = False
            if ch.type == "email":
                raw = cfg.get("recipients") or cfg.get("email") or cfg.get("to") or []
                if isinstance(raw, str):
                    raw = [raw]
                recipients = [r.strip() for r in raw
                              if isinstance(r, str) and "@" in r][:_MAX_RECIPIENTS]
                ok = any(send_email(r, title, body) for r in recipients)
            elif ch.type == "telegram":
                token = cfg.get("bot_token") or settings.TELEGRAM_BOT_TOKEN
                ok = _send_telegram(cfg.get("chat_id"), token, f"{title}\n{body}")
            if ok:
                delivered += 1
                db.add(Notification(workspace_id=workspace_id, title=title,
                                    body=body, severity=severity,
                                    channel=ch.type, service_id=service_id,
                                    incident_id=incident_id))
        except Exception:  # noqa: BLE001 - one bad channel must not block others
            log.exception("alert dispatch failed for channel %s", ch.type)
    return delivered


def evaluate_alerts(db, service, res):
    rules = db.query(AlertRule).filter_by(workspace_id=service.workspace_id, enabled=True).all()
    now = datetime.now(UTC)
    for r in rules:
        if r.service_id and str(r.service_id) != str(service.id):
            continue
        triggered = False
        value = None
        if r.metric == "response_time" and res.get("response_time_ms") is not None:
            value = res["response_time_ms"]
            triggered = _cmp(value, r.operator, r.threshold)
        elif r.metric == "downtime":
            value = 1 if res["status"] == "down" else 0
            triggered = _cmp(value, r.operator, r.threshold)
        elif r.metric == "ssl_expiry" and res.get("ssl_days_left") is not None:
            value = res["ssl_days_left"]
            triggered = _cmp(value, r.operator, r.threshold)
        if not triggered:
            continue
        _last = r.last_triggered_at
        if _last is not None and _last.tzinfo is None:
            _last = _last.replace(tzinfo=UTC)
        if _last and (now - _last).total_seconds() < (r.cooldown_seconds or 3600):
            continue
        r.last_triggered_at = now
        title = f"Alert: {r.name}"
        body = f"{r.metric} {r.operator} {r.threshold} (value={value}) on {service.name}"
        db.add(Notification(workspace_id=service.workspace_id, title=title,
                            body=body, severity=r.severity, channel="in_app",
                            service_id=service.id))
        dispatch_channels(db, service.workspace_id, title, body,
                          severity=r.severity, service_id=service.id)
    db.flush()
