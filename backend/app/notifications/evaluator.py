from datetime import UTC, datetime

from app.models import AlertRule, Notification


def _cmp(value, operator, threshold):
    return {"gt": value>threshold, "lt": value<threshold,
            "gte": value>=threshold, "lte": value<=threshold,
            "eq": value==threshold}.get(operator, False)
def evaluate_alerts(db, service, res):
    rules=db.query(AlertRule).filter_by(workspace_id=service.workspace_id, enabled=True).all()
    now=datetime.now(UTC)
    for r in rules:
        if r.service_id and str(r.service_id)!=str(service.id): continue
        triggered=False; value=None
        if r.metric=="response_time" and res.get("response_time_ms") is not None:
            value=res["response_time_ms"]; triggered=_cmp(value, r.operator, r.threshold)
        elif r.metric=="downtime":
            value=1 if res["status"]=="down" else 0; triggered=_cmp(value, r.operator, r.threshold)
        elif r.metric=="ssl_expiry" and res.get("ssl_days_left") is not None:
            value=res["ssl_days_left"]; triggered=_cmp(value, r.operator, r.threshold)
        if not triggered: continue
        _last=r.last_triggered_at
        if _last is not None and _last.tzinfo is None: _last=_last.replace(tzinfo=UTC)
        if _last and (now-_last).total_seconds() < (r.cooldown_seconds or 3600): continue
        r.last_triggered_at=now
        db.add(Notification(workspace_id=service.workspace_id, title=f"Alert: {r.name}", body=f"{r.metric} {r.operator} {r.threshold} (value={value}) on {service.name}", severity=r.severity, channel="in_app", service_id=service.id))
    db.flush()
