"""composite indexes for dashboard/analytics/agent-metric queries

Revision ID: a3f7c1d92e08
Revises: 7a1c9e2b3f44
Create Date: 2026-12-26

Single-column indexes forced sorts/scans for the hot paths:
health_checks by (service|workspace, checked_at), metric_records by
(agent, recorded_at) and (workspace, metric, recorded_at), incident
dedup lookups by (service, reason, status), notifications by
(workspace, read, created_at).
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a3f7c1d92e08'
down_revision: str | None = '7a1c9e2b3f44'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INDEXES = [
    ('ix_health_checks_service_checked', 'health_checks', ['service_id', 'checked_at']),
    ('ix_health_checks_workspace_checked', 'health_checks', ['workspace_id', 'checked_at']),
    ('ix_metric_records_agent_recorded', 'metric_records', ['agent_id', 'recorded_at']),
    ('ix_metric_records_ws_metric_recorded', 'metric_records', ['workspace_id', 'metric', 'recorded_at']),
    ('ix_incidents_workspace_status', 'incidents', ['workspace_id', 'status']),
    ('ix_incidents_service_reason_status', 'incidents', ['service_id', 'reason', 'status']),
    ('ix_notifications_ws_read_created', 'notifications', ['workspace_id', 'read', 'created_at']),
]


def upgrade() -> None:
    for name, table, cols in _INDEXES:
        op.create_index(name, table, cols, if_not_exists=True)


def downgrade() -> None:
    for name, table, _cols in reversed(_INDEXES):
        op.drop_index(name, table_name=table, if_exists=True)
