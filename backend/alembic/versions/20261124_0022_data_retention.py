"""Data retention (R25, A20): product warranty, the retention setting, its admin menu node.

- `products.warranty_months` (0 = none).
- `data_retention`: one row, N years (default 10, open question 13).
- Admin menu: "Retensi Data" (`/admin/settings/retention`, SUPERADMIN only) at the
  end of the group that holds Staf (`/admin/users`), wherever the Menu Builder moved it.

Revision ID: 0022
Revises: 0021
Create Date: 2026-11-24
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (text, url, icon, permission_key), appended to the group of the node whose url is SIBLING_URL.
# tests/factories.py seeds the same nodes from here.
SIBLING_URL = "/admin/users"
ADMIN_NODES = [("Retensi Data", "/admin/settings/retention", None, "settings")]


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("warranty_months", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_check_constraint(
        "ck_products_warranty_months",
        "products",
        "warranty_months >= 0 AND warranty_months <= 600",
    )
    op.create_table(
        "data_retention",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("years", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_data_retention_singleton"),
        sa.CheckConstraint("years >= 1 AND years <= 50", name="ck_data_retention_years"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO data_retention (id, years) VALUES (1, 10)")
    bind = op.get_bind()
    parent = bind.execute(
        sa.text(
            "SELECT parent_id FROM menu_nodes WHERE menu_key = 'admin' AND url = :u LIMIT 1"
        ).bindparams(u=SIBLING_URL)
    ).scalar()
    pos = bind.execute(
        sa.text(
            "SELECT coalesce(max(position), -1) + 1 FROM menu_nodes "
            "WHERE menu_key = 'admin' AND parent_id IS NOT DISTINCT FROM :p"
        ).bindparams(p=parent)
    ).scalar()
    for i, (text, url, icon, key) in enumerate(ADMIN_NODES):
        op.execute(
            sa.text(
                "INSERT INTO menu_nodes (id, menu_key, parent_id, position, text, url, icon, "
                "is_parent, permission_key) VALUES (:id, 'admin', :p, :pos, :t, :u, :i, false, :k)"
            ).bindparams(
                id=uuid.uuid7(), p=parent, pos=(pos or 0) + i, t=text, u=url, i=icon, k=key
            )
        )


def downgrade() -> None:
    for _, url, _, _ in ADMIN_NODES:
        op.execute(
            sa.text("DELETE FROM menu_nodes WHERE menu_key = 'admin' AND url = :u").bindparams(
                u=url
            )
        )
    op.drop_table("data_retention")
    op.drop_constraint("ck_products_warranty_months", "products", type_="check")
    op.drop_column("products", "warranty_months")
