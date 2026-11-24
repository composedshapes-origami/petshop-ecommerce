"""First-party ad attribution on orders, and the "Sumber Iklan" report menu (R26, D42).

- `orders` gets the first UTM / click-ID landing the browser sent at checkout,
  plus an index on `paid_at` for the attribution report (A21), which groups paid
  orders by source / medium / campaign. That report reads `orders`, not the
  sales aggregates, because attribution is a per-order label (D42).
- A "Sumber Iklan" node under Laporan, with the same grants as the sales report
  node, so roles that already see Penjualan see it in the sidebar too.

Numbered 0018 because 0015-0017 are taken on `feat/marketplace` (PR #7). Whichever
branch merges second re-points its first migration's `down_revision` at the
other's head, so there is one chain (see project_status.md).

Revision ID: 0018
Revises: 0014
Create Date: 2026-11-24
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "0018"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
STR = sqlmodel.sql.sqltypes.AutoString

COLUMNS: list[tuple[str, sa.types.TypeEngine[object]]] = [
    ("utm_source", STR(length=100)),
    ("utm_medium", STR(length=100)),
    ("utm_campaign", STR(length=100)),
    ("utm_term", STR(length=100)),
    ("utm_content", STR(length=100)),
    ("gclid", STR(length=255)),
    ("fbclid", STR(length=255)),
    ("ttclid", STR(length=255)),
    ("landing_path", STR(length=200)),
    ("attributed_at", TZ),
]

# tests/factories.py seeds the same node.
REPORT_NODE = ("Sumber Iklan", "/admin/reports/attribution")
SIBLING_URL = "/admin/reports/sales"


def upgrade() -> None:
    for name, type_ in COLUMNS:
        op.add_column("orders", sa.Column(name, type_, nullable=True))
    op.create_index("ix_orders_paid_at", "orders", ["paid_at"])
    _seed_menu()


def downgrade() -> None:
    # role_permissions rows go with the node (ON DELETE CASCADE).
    op.execute(
        sa.text("DELETE FROM menu_nodes WHERE menu_key = 'admin' AND url = :u").bindparams(
            u=REPORT_NODE[1]
        )
    )
    op.drop_index("ix_orders_paid_at", table_name="orders")
    for name, _ in reversed(COLUMNS):
        op.drop_column("orders", name)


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
    position = bind.execute(
        sa.text(
            "SELECT coalesce(max(position), -1) + 1 FROM menu_nodes "
            "WHERE menu_key = 'admin' AND parent_id IS NOT DISTINCT FROM :p"
        ).bindparams(p=parent)
    ).scalar()
    node_id = uuid.uuid7()
    op.execute(
        sa.text(
            "INSERT INTO menu_nodes (id, menu_key, parent_id, position, text, url, icon, "
            "is_parent, permission_key) "
            "VALUES (:id, 'admin', :p, :pos, :t, :u, NULL, false, 'reports')"
        ).bindparams(id=node_id, p=parent, pos=position or 0, t=REPORT_NODE[0], u=REPORT_NODE[1])
    )
    if sibling:
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, menu_node_id, permission_code) "
                "SELECT role_id, :new, permission_code FROM role_permissions "
                "WHERE menu_node_id = :old"
            ).bindparams(new=node_id, old=sibling["id"])
        )
