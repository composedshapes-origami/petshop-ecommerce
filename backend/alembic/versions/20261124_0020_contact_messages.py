"""Contact form messages (P12): stored, so the form can be rate limited and nothing is lost.

Revision ID: 0020
Revises: 0019
Create Date: 2026-11-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "contact_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(200), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("ip", sa.String(45), nullable=True),
        sa.Column("emailed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_contact_messages_ip_created_at", "contact_messages", ["ip", "created_at"])
    op.create_index(
        "ix_contact_messages_email_created_at", "contact_messages", ["email", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_contact_messages_email_created_at", table_name="contact_messages")
    op.drop_index("ix_contact_messages_ip_created_at", table_name="contact_messages")
    op.drop_table("contact_messages")
