"""Real marketplace connectors (R24, D44): encrypted tokens and the OAuth state.

`marketplace_connections` gains the encrypted secrets (tokens or the seller's API key),
token expiry times, non-secret connector ids (`extra`) and the pending authorisation's
hashed `state`, its expiry and the SUPERADMIN who started it.

Revision ID: 0026
Revises: 0025
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "marketplace_connections"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("secrets_enc", sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column("access_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(TABLE, sa.Column("refresh_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        TABLE,
        sa.Column(
            "extra",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column(
        TABLE,
        sa.Column("oauth_state_hash", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
    )
    op.add_column(
        TABLE, sa.Column("oauth_state_expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(TABLE, sa.Column("oauth_user_id", sa.Uuid(), nullable=True))
    op.create_index(
        "ix_marketplace_connections_oauth_state_hash", TABLE, ["oauth_state_hash"], unique=False
    )
    op.create_foreign_key(
        "fk_marketplace_connections_oauth_user_id_users",
        TABLE,
        "users",
        ["oauth_user_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_marketplace_connections_oauth_user_id_users", TABLE, type_="foreignkey")
    op.drop_index("ix_marketplace_connections_oauth_state_hash", table_name=TABLE)
    for column in (
        "oauth_user_id",
        "oauth_state_expires_at",
        "oauth_state_hash",
        "extra",
        "refresh_expires_at",
        "access_expires_at",
        "secrets_enc",
    ):
        op.drop_column(TABLE, column)
