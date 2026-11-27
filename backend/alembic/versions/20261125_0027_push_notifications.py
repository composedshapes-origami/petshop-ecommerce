"""Push notifications (R27, D46, A23, A24).

- `push_subscriptions`: one row per browser, with its categories.
- `push_outbox`: notifications committed with their change, sent after the commit.
- `push_broadcasts`: A24 promos, at most one per WIB day (partial unique index).
- `push_alert_marks`: "already sent" keys for reminders and staff alerts.
- Admin menu:
  - "Push Broadcast" (`/admin/content/push`, key `content`) under Konten, next to
    Banner, with Banner's grants (promos are banner-like content).
  - "Notifikasi" (`/admin/notifikasi`, key `notifikasi`) at the top level, after the
    last group. Every active staff member sees it for their own settings, so it has
    no grants and isn't in the RBAC matrix.

Revision ID: 0027
Revises: 0026
Create Date: 2026-11-25
"""

import uuid
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)

# (text, url, icon, permission_key) appended to the group of SIBLING_URL, with the
# grants of GRANTS_FROM. tests/factories.py seeds the same nodes from here.
SIBLING_URL = "/admin/content/banners"
GRANTS_FROM = "/admin/content/banners"
ADMIN_NODES: list[Any] = [("Push Broadcast", "/admin/content/push", None, "content")]
# Top level, no grants (A23 is every staff member's own page).
SELF_NODES: list[Any] = [("Notifikasi", "/admin/notifikasi", "bell", "notifikasi")]


def upgrade() -> None:
    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("audience", sa.String(8), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("p256dh", sa.String(200), nullable=False),
        sa.Column("auth", sa.String(100), nullable=False),
        sa.Column("device_label", sa.String(80), nullable=False, server_default=""),
        sa.Column("categories", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("last_sent_at", TZ, nullable=True),
        sa.Column("failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("disabled_at", TZ, nullable=True),
        sa.CheckConstraint(
            "audience IN ('customer', 'staff')", name="ck_push_subscriptions_audience"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("endpoint", name="push_subscriptions_endpoint_key"),
    )
    op.create_index("ix_push_subscriptions_user_id", "push_subscriptions", ["user_id"])
    op.create_index(
        "ix_push_subscriptions_categories",
        "push_subscriptions",
        ["categories"],
        postgresql_using="gin",
    )

    op.create_table(
        "push_broadcasts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(60), nullable=False),
        sa.Column("body", sa.String(160), nullable=False),
        sa.Column("url", sa.String(300), nullable=False),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("scheduled_at", TZ, nullable=False),
        sa.Column("send_day", sa.String(10), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("sent_at", TZ, nullable=True),
        sa.Column("recipients", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("delivered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint(
            "status IN ('scheduled', 'sending', 'sent', 'cancelled')",
            name="ck_push_broadcasts_status",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_push_broadcasts_status_scheduled_at", "push_broadcasts", ["status", "scheduled_at"]
    )
    op.create_index(
        "uq_push_broadcasts_send_day",
        "push_broadcasts",
        ["send_day"],
        unique=True,
        postgresql_where=sa.text("status <> 'cancelled'"),
    )

    op.create_table(
        "push_outbox",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("target", sa.String(10), nullable=False),
        sa.Column("event", sa.String(32), nullable=False),
        sa.Column("user_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("section", sa.String(20), nullable=True),
        sa.Column("endpoint", sa.Text(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ttl", sa.Integer(), nullable=False),
        sa.Column("urgency", sa.String(8), nullable=False),
        sa.Column("broadcast_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("sent_at", TZ, nullable=True),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint(
            "target IN ('users', 'staff', 'broadcast', 'test')", name="ck_push_outbox_target"
        ),
        sa.ForeignKeyConstraint(["broadcast_id"], ["push_broadcasts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_push_outbox_pending",
        "push_outbox",
        ["created_at"],
        postgresql_where=sa.text("sent_at IS NULL"),
    )

    op.create_table(
        "push_alert_marks",
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )
    _seed_menu()


def downgrade() -> None:
    # role_permissions rows go with the nodes (ON DELETE CASCADE).
    for _, url, _, _ in (*ADMIN_NODES, *SELF_NODES):
        op.execute(
            sa.text("DELETE FROM menu_nodes WHERE menu_key = 'admin' AND url = :u").bindparams(
                u=url
            )
        )
    op.drop_table("push_alert_marks")
    op.drop_index("ix_push_outbox_pending", table_name="push_outbox")
    op.drop_table("push_outbox")
    op.drop_index("uq_push_broadcasts_send_day", table_name="push_broadcasts")
    op.drop_index("ix_push_broadcasts_status_scheduled_at", table_name="push_broadcasts")
    op.drop_table("push_broadcasts")
    op.drop_index("ix_push_subscriptions_categories", table_name="push_subscriptions")
    op.drop_index("ix_push_subscriptions_user_id", table_name="push_subscriptions")
    op.drop_table("push_subscriptions")


def _next_position(parent: Any) -> int:
    return int(
        op.get_bind()
        .execute(
            sa.text(
                "SELECT coalesce(max(position), -1) + 1 FROM menu_nodes "
                "WHERE menu_key = 'admin' AND parent_id IS NOT DISTINCT FROM :p"
            ).bindparams(p=parent)
        )
        .scalar()
        or 0
    )


def _insert(parent: Any, position: int, node: Any) -> uuid.UUID:
    text, url, icon, key = node
    node_id = uuid.uuid7()
    op.execute(
        sa.text(
            "INSERT INTO menu_nodes (id, menu_key, parent_id, position, text, url, icon, "
            "is_parent, permission_key) VALUES (:id, 'admin', :p, :pos, :t, :u, :i, false, :k)"
        ).bindparams(id=node_id, p=parent, pos=position, t=text, u=url, i=icon, k=key)
    )
    return node_id


def _seed_menu() -> None:
    bind = op.get_bind()
    sibling = (
        bind.execute(
            sa.text(
                "SELECT id, parent_id FROM menu_nodes WHERE menu_key = 'admin' AND url = :u "
                "ORDER BY position LIMIT 1"
            ).bindparams(u=SIBLING_URL)
        )
        .mappings()
        .first()
    )
    parent = sibling["parent_id"] if sibling else None
    source = bind.execute(
        sa.text(
            "SELECT id FROM menu_nodes WHERE menu_key = 'admin' AND url = :u "
            "ORDER BY position LIMIT 1"
        ).bindparams(u=GRANTS_FROM)
    ).scalar()
    position = _next_position(parent)
    for i, node in enumerate(ADMIN_NODES):
        node_id = _insert(parent, position + i, node)
        if source is not None:
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, menu_node_id, permission_code) "
                    "SELECT role_id, :new, permission_code FROM role_permissions "
                    "WHERE menu_node_id = :old"
                ).bindparams(new=node_id, old=source)
            )
    top = _next_position(None)
    for i, node in enumerate(SELF_NODES):
        _insert(None, top + i, node)
