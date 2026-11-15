"""Orders keep the shipping service's name as the customer saw it (R13, R16).

`courier_service` stays KiriminAja's service code (needed to book a pickup);
the name ("SPX Economy") is what the payment page and admin show. Older
orders keep NULL and fall back to the code.

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "courier_service_name", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("orders", "courier_service_name")
