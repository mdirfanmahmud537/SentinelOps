from datetime import datetime, timezone, timedelta
from app.models import AlertRule, Notification
def evaluate_alerts(db, service, res):
    rules=db.query(AlertRule).filter_by(workspace_id=service.workspace_id, enabled=True).all()
    now=datetime.now(timezone.utc)
    for r in rules:
        if r.service_id and str(r.service_id)!=str(service.id): continue
        triggered=False; value=None
        if r.metric=="response_time" and res.get("response_time_ms") is not None:
            value=res["response_time_ms"]; triggered=(value>r.threshold) if r.operator=="gt" else (value<r.threshold)
        elif r.metric=="downtime":
            value=1 if res["status"]=="down" else 0; triggered=(value>r.threshold) if r.operator=="gt" else False
        elif r.metric=="ssl_expiry" and res.get("ssl_days_left") is not None:
            value=res["ssl_days_left"]; triggered=(value<r.threshold) if r.operator=="lt" else (value>r.threshold)
        if not triggered: continue
        if r.last_triggered_at and (now-r.last_triggered_at).total_seconds() < (r.cooldown_seconds or 3600): continue
        r.last_triggered_at=now
        db.add(Notification(workspace_id=service.workspace_id, title=f"Alert: {r.name}", body=f"{r.metric} {r.operator} {r.threshold} (value={value}) on {service.name}", severity=r.severity, channel="in_app", service_id=service.id))
    db.flush()
