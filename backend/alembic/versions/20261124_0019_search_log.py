"""Storefront search log and the "Kata Kunci Populer" report menu (R26, A22, D42).

- `search_events`: one row per submitted search (normalised term, result count,
  time). No user, IP or session. A plain table, not a hypertable: it's small, and
  the Render demo has no TimescaleDB (D34).
- A "Kata Kunci Populer" node under Laporan with the Penjualan node's grants.

Revision ID: 0019
Revises: 0018
Create Date: 2026-11-24
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# tests/factories.py seeds the same node.
REPORT_NODE = ("Kata Kunci Populer", "/admin/reports/search-terms")
SIBLING_URL = "/admin/reports/sales"


def upgrade() -> None:
    op.create_table(
        "search_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("term", sa.String(100), nullable=False),
        sa.Column("result_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_search_events_created_at", "search_events", ["created_at"])
    op.create_index("ix_search_events_term_created_at", "search_events", ["term", "created_at"])
    _seed_menu()


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM menu_nodes WHERE menu_key = 'admin' AND url = :u").bindparams(
            u=REPORT_NODE[1]
        )
    )
    op.drop_index("ix_search_events_term_created_at", table_name="search_events")
    op.drop_index("ix_search_events_created_at", table_name="search_events")
    op.drop_table("search_events")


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
