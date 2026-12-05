"""add services.allow_private

Revision ID: 7a1c9e2b3f44
Revises: 95c0b4eadfd7
Create Date: 2026-12-05

Explicit admin/owner opt-in to allow private/loopback monitoring targets for a
service (controlled local monitoring, e.g. the demo service). Default False
keeps the SSRF-safe public-only behaviour.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '7a1c9e2b3f44'
down_revision: str | None = '95c0b4eadfd7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('services', sa.Column('allow_private', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column('services', 'allow_private')
