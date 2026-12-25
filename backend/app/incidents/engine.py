from datetime import UTC, datetime

from app.core.broadcast import broadcaster
from app.core.deps import ensure_aware
from app.models import Incident, IncidentEvent, Notification
from app.services.common import incident_out


def _now(): return datetime.now(UTC)
def severity_for(status, ssl_days=None):
    if status=="down": return "critical"
    if status=="degraded": return "high"
    if ssl_days is not None and ssl_days<14: return "medium"
    return "high"
def create_incident_if_needed(db, service, reason, status, error=None):
    existing=db.query(Incident).filter_by(service_id=service.id, reason=reason, status="detected").first()
    if not existing:
        existing=db.query(Incident).filter(Incident.service_id==service.id, Incident.reason==reason, Incident.status.in_(["detected","acknowledged","investigating"])).first()
    if existing: return existing, False
    sev=severity_for(status)
    inc=Incident(workspace_id=service.workspace_id, service_id=service.id, title=f"{service.name} is {status}", description=error or f"Service {service.name} reported {status}", severity=sev, status="detected", reason=reason, created_by="system")
    db.add(inc); db.flush()
    db.add(IncidentEvent(incident_id=inc.id, event_type="detected", message=f"Incident detected: {inc.title}"))
    db.add(Notification(workspace_id=service.workspace_id, title=inc.title, body=inc.description, severity=sev, channel="in_app", service_id=service.id, incident_id=inc.id))
    broadcaster.publish(service.workspace_id, "incident", incident_out(inc))
    return inc, True
def auto_resolve(db, service):
    opens=db.query(Incident).filter(Incident.service_id==service.id, Incident.status.in_(["detected","acknowledged","investigating"])).all()
    for inc in opens:
        inc.status="resolved"; inc.resolved_at=_now()
        if inc.detected_at: inc.duration_seconds=int((inc.resolved_at-ensure_aware(inc.detected_at)).total_seconds())
        db.add(IncidentEvent(incident_id=inc.id, event_type="recovered", message="Service recovered; incident auto-resolved"))
        broadcaster.publish(service.workspace_id, "incident", incident_out(inc))
    return opens
