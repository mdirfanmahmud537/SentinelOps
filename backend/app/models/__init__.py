import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

from app.db import Base


def _uuid(): return uuid.uuid4()
def _now(): return datetime.now(UTC)
class User(Base):
    __tablename__="users"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    email=Column(String(255), unique=True, nullable=False, index=True)
    password_hash=Column(String(255), nullable=False)
    full_name=Column(String(255), nullable=False, default="")
    timezone=Column(String(64), default="UTC")
    language=Column(String(10), default="en")
    email_verified=Column(Boolean, default=False)
    created_at=Column(DateTime(timezone=True), default=_now)
    updated_at=Column(DateTime(timezone=True), default=_now, onupdate=_now)
class Workspace(Base):
    __tablename__="workspaces"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name=Column(String(255), nullable=False)
    created_at=Column(DateTime(timezone=True), default=_now)
    settings_json=Column(JSON, default=dict)
class WorkspaceMember(Base):
    __tablename__="workspace_members"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role=Column(String(20), nullable=False, default="viewer")
    joined_at=Column(DateTime(timezone=True), default=_now)
    __table_args__=(UniqueConstraint("workspace_id","user_id", name="uq_ws_user"),)
class RefreshToken(Base):
    __tablename__="refresh_tokens"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash=Column(String(255), nullable=False, unique=True, index=True)
    revoked=Column(Boolean, default=False)
    expires_at=Column(DateTime(timezone=True), nullable=False)
    created_at=Column(DateTime(timezone=True), default=_now)
class EmailToken(Base):
    __tablename__="email_tokens"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash=Column(String(255), nullable=False, unique=True, index=True)
    kind=Column(String(20), nullable=False)  # verify|reset
    expires_at=Column(DateTime(timezone=True), nullable=False)
    used=Column(Boolean, default=False)
    created_at=Column(DateTime(timezone=True), default=_now)
class Invite(Base):
    __tablename__="invites"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    email=Column(String(255), nullable=False)
    role=Column(String(20), nullable=False, default="viewer")
    token=Column(String(255), unique=True, nullable=False, index=True)
    expires_at=Column(DateTime(timezone=True), nullable=False)
    used=Column(Boolean, default=False)
    created_by=Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at=Column(DateTime(timezone=True), default=_now)
class Service(Base):
    __tablename__="services"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name=Column(String(255), nullable=False)
    type=Column(String(20), nullable=False, default="website")  # website|api|tcp|dns
    url=Column(String(2048))
    host=Column(String(255))
    port=Column(Integer)
    method=Column(String(10), default="GET")
    interval_seconds=Column(Integer, default=60)
    timeout_seconds=Column(Integer, default=10)
    expected_status=Column(Integer, default=200)
    headers_enc=Column(Text)
    auth_header_enc=Column(Text)
    allow_write_methods=Column(Boolean, default=False)
    expected_json_path=Column(String(512))
    expected_json_value=Column(String(512))
    check_ssl=Column(Boolean, default=False)
    is_public=Column(Boolean, default=False)
    # Explicit admin/owner opt-in: allow private/loopback targets for this service
    # (controlled local monitoring, e.g. the demo service). Default False = SSRF-safe.
    allow_private=Column(Boolean, default=False)
    status=Column(String(20), default="unknown")
    last_checked_at=Column(DateTime(timezone=True))
    uptime_30d=Column(Float, default=None)
    avg_response_ms=Column(Float, default=None)
    created_at=Column(DateTime(timezone=True), default=_now)
    updated_at=Column(DateTime(timezone=True), default=_now, onupdate=_now)
class HealthCheck(Base):
    __tablename__="health_checks"
    __table_args__=(Index("ix_health_checks_service_checked","service_id","checked_at"),
                    Index("ix_health_checks_workspace_checked","workspace_id","checked_at"))
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    status=Column(String(20), nullable=False)
    status_code=Column(Integer)
    response_time_ms=Column(Float)
    error=Column(Text)
    dns_ms=Column(Float)
    ssl_days_left=Column(Integer)
    checked_at=Column(DateTime(timezone=True), default=_now, index=True)
class MetricRecord(Base):
    __tablename__="metric_records"
    __table_args__=(Index("ix_metric_records_agent_recorded","agent_id","recorded_at"),
                    Index("ix_metric_records_ws_metric_recorded","workspace_id","metric","recorded_at"))
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), index=True)
    agent_id=Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    metric=Column(String(64), nullable=False)  # response_time|cpu|memory|disk|net_rx|net_tx|...
    value=Column(Float, nullable=False)
    recorded_at=Column(DateTime(timezone=True), default=_now, index=True)
    extra=Column(JSON, default=dict)
class Agent(Base):
    __tablename__="agents"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name=Column(String(255), nullable=False)
    hostname=Column(String(255))
    os_info=Column(String(255))
    api_key_hash=Column(String(255))
    status=Column(String(20), default="unknown")
    last_heartbeat_at=Column(DateTime(timezone=True))
    created_at=Column(DateTime(timezone=True), default=_now)
class Incident(Base):
    __tablename__="incidents"
    __table_args__=(Index("ix_incidents_workspace_status","workspace_id","status"),
                    Index("ix_incidents_service_reason_status","service_id","reason","status"))
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), index=True)
    agent_id=Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL"), index=True)
    title=Column(String(512), nullable=False)
    description=Column(Text, default="")
    severity=Column(String(20), default="medium")
    status=Column(String(20), default="detected")
    reason=Column(String(255), default="down")
    detected_at=Column(DateTime(timezone=True), default=_now)
    acknowledged_at=Column(DateTime(timezone=True))
    resolved_at=Column(DateTime(timezone=True))
    duration_seconds=Column(Integer)
    assigned_to=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    root_cause=Column(Text)
    resolution_notes=Column(Text)
    created_by=Column(String(20), default="system")
    created_at=Column(DateTime(timezone=True), default=_now)
class IncidentEvent(Base):
    __tablename__="incident_events"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    incident_id=Column(UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type=Column(String(64), nullable=False)
    message=Column(Text, default="")
    actor_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at=Column(DateTime(timezone=True), default=_now)
class IncidentComment(Base):
    __tablename__="incident_comments"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    incident_id=Column(UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    body=Column(Text, nullable=False)
    created_at=Column(DateTime(timezone=True), default=_now)
class AlertRule(Base):
    __tablename__="alert_rules"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name=Column(String(255), nullable=False)
    metric=Column(String(64), nullable=False)
    operator=Column(String(10), default="gt")
    threshold=Column(Float, nullable=False)
    duration_seconds=Column(Integer, default=0)
    severity=Column(String(20), default="high")
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"))
    enabled=Column(Boolean, default=True)
    cooldown_seconds=Column(Integer, default=3600)
    last_triggered_at=Column(DateTime(timezone=True))
    created_at=Column(DateTime(timezone=True), default=_now)
class Notification(Base):
    __tablename__="notifications"
    __table_args__=(Index("ix_notifications_ws_read_created","workspace_id","read","created_at"),)
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    title=Column(String(512), nullable=False)
    body=Column(Text, default="")
    severity=Column(String(20), default="medium")
    channel=Column(String(20), default="in_app")
    read=Column(Boolean, default=False)
    incident_id=Column(UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="SET NULL"))
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"))
    created_at=Column(DateTime(timezone=True), default=_now)
class NotificationChannel(Base):
    __tablename__="notification_channels"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    type=Column(String(20), nullable=False)  # email|telegram
    config_enc=Column(Text)
    status=Column(String(20), default="configured")
    created_at=Column(DateTime(timezone=True), default=_now)
class AIAnalysis(Base):
    __tablename__="ai_analysis"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), index=True)
    agent_id=Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL"))
    incident_id=Column(UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="SET NULL"))
    type=Column(String(20), default="anomaly")
    title=Column(String(512), nullable=False)
    summary=Column(Text, default="")
    observed=Column(JSON, default=dict)
    inferred_causes=Column(JSON, default=list)
    suggested_actions=Column(JSON, default=list)
    confidence=Column(Float, default=0.5)
    data_sufficient=Column(Boolean, default=True)
    model=Column(String(32), default="statistical")
    created_at=Column(DateTime(timezone=True), default=_now)
class AuditLog(Base):
    __tablename__="audit_logs"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    actor_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    action=Column(String(128), nullable=False)
    resource=Column(String(128), default="")
    details=Column(JSON, default=dict)
    created_at=Column(DateTime(timezone=True), default=_now, index=True)
class ApiKey(Base):
    __tablename__="api_keys"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name=Column(String(255), nullable=False)
    key_hash=Column(String(255), nullable=False, unique=True)
    key_prefix=Column(String(12), default="")
    scopes=Column(JSON, default=list)
    revoked=Column(Boolean, default=False)
    created_by=Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at=Column(DateTime(timezone=True), default=_now)
    last_used_at=Column(DateTime(timezone=True))
class StatusPage(Base):
    __tablename__="status_pages"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    slug=Column(String(255), unique=True, nullable=False, index=True)
    title=Column(String(255), nullable=False)
    service_ids=Column(JSON, default=list)
    created_at=Column(DateTime(timezone=True), default=_now)
class MaintenanceWindow(Base):
    __tablename__="maintenance_windows"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    status_page_id=Column(UUID(as_uuid=True), ForeignKey("status_pages.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    title=Column(String(255), nullable=False)
    message=Column(Text, default="")
    starts_at=Column(DateTime(timezone=True), nullable=False)
    ends_at=Column(DateTime(timezone=True), nullable=False)
    created_at=Column(DateTime(timezone=True), default=_now)
class RecoveryExecution(Base):
    __tablename__="recovery_executions"
    id=Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    workspace_id=Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    action_id=Column(String(64), nullable=False)
    dry_run=Column(Boolean, default=False)
    result=Column(JSON, default=dict)
    actor_id=Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    service_id=Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"))
    agent_id=Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL"))
    created_at=Column(DateTime(timezone=True), default=_now)
