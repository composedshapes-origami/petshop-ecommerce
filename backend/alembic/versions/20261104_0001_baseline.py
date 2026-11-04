"""Baseline: enable TimescaleDB.

Revision ID: 0001
Revises:
Create Date: 2026-11-04

Tables arrive with their milestones (M2 catalog, M4 orders, ...). Hypertables
are created in those migrations with op.execute() (D5).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS timescaledb")
