"""Marketplace pricing (R23, A18, D40): dated fee sets, their lines, listed prices.

- `marketplace_fee_sets` + `marketplace_fee_lines`: per platform, category and seller program,
  from a date. Rates are data, edited in A18. No rates are seeded (open question 14).
- `marketplace_listings`: our variant on a platform, with its listed price (R24 adds the SKU
  mapping and stock columns).
- Admin menu: a "Marketplace" group (key `marketplace`) on the top level, just before the
  group that holds Staf (`/admin/users`, "Pengaturan Admin"), with "Harga Jual"
  (`/admin/marketplace/pricing`).

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-19
"""

import uuid
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same shape as 0015 (tests/factories.py seeds from here): top level, one group, placed
# before the top-level group that holds BEFORE_GROUP_OF.
SIBLING_URL: str | None = None
BEFORE_GROUP_OF = "/admin/users"
ADMIN_NODES: list[Any] = [
    (
        "Marketplace",
        None,
        "globe",
        None,
        [("Harga Jual", "/admin/marketplace/pricing", None, "marketplace")],
    )
]


def _insert(parent: uuid.UUID | None, nodes: list[Any], at: int | None = None) -> None:
    bind = op.get_bind()
    pos = (
        at
        if at is not None
        else bind.execute(
            sa.text(
                "SELECT coalesce(max(position), -1) + 1 FROM menu_nodes "
                "WHERE menu_key = 'admin' AND parent_id IS NOT DISTINCT FROM :p"
            ).bindparams(p=parent)
        ).scalar()
    )
    for i, (text, url, icon, key, *children) in enumerate(nodes):
        node_id = uuid.uuid7()
        op.execute(
            sa.text(
                "INSERT INTO menu_nodes (id, menu_key, parent_id, position, text, url, icon, "
                "is_parent, permission_key) VALUES (:id, 'admin', :p, :pos, :t, :u, :i, :ip, :k)"
            ).bindparams(
                id=node_id,
                p=parent,
                pos=(pos or 0) + i,
                t=text,
                u=url,
                i=icon,
                ip=bool(children),
                k=key,
            )
        )
        if children:
            _insert(node_id, children[0])


def _seed_menu() -> None:
    bind = op.get_bind()
    before = bind.execute(
        sa.text(
            "SELECT g.position FROM menu_nodes c JOIN menu_nodes g ON g.id = c.parent_id "
            "WHERE c.menu_key = 'admin' AND c.url = :u AND g.parent_id IS NULL LIMIT 1"
        ).bindparams(u=BEFORE_GROUP_OF)
    ).scalar()
    if before is None:
        _insert(None, ADMIN_NODES)
        return
    op.execute(
        sa.text(
            "UPDATE menu_nodes SET position = position + :n "
            "WHERE menu_key = 'admin' AND parent_id IS NULL AND position >= :p"
        ).bindparams(n=len(ADMIN_NODES), p=before)
    )
    _insert(None, ADMIN_NODES, at=before)


def _unseed_menu() -> None:
    # Children first; the group is removed only if nothing else was put in it.
    op.execute(
        sa.text(
            "DELETE FROM menu_nodes WHERE menu_key = 'admin' AND url = '/admin/marketplace/pricing'"
        )
    )
    bind = op.get_bind()
    gone = bind.execute(
        sa.text(
            "DELETE FROM menu_nodes n WHERE n.menu_key = 'admin' AND n.text = 'Marketplace' "
            "AND n.parent_id IS NULL AND n.is_parent "
            "AND NOT EXISTS (SELECT 1 FROM menu_nodes c WHERE c.parent_id = n.id) "
            "RETURNING n.position"
        )
    ).scalar()
    if gone is not None:
        op.execute(
            sa.text(
                "UPDATE menu_nodes SET position = position - 1 "
                "WHERE menu_key = 'admin' AND parent_id IS NULL AND position > :p"
            ).bindparams(p=gone)
        )


def upgrade() -> None:
    op.create_table(
        "marketplace_fee_sets",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("platform", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("seller_program", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("percent_base", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False),
        sa.Column("rounding_step", sa.Integer(), nullable=False),
        sa.Column("notes", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.CheckConstraint(
            "percent_base IN ('after_seller_voucher', 'price')",
            name="ck_marketplace_fee_sets_percent_base",
        ),
        sa.CheckConstraint(
            "platform IN ('tiktok_shop', 'shopee', 'tokopedia', 'blibli', 'lazada')",
            name="ck_marketplace_fee_sets_platform",
        ),
        sa.CheckConstraint(
            "rounding_step >= 0 AND rounding_step <= 100000",
            name="ck_marketplace_fee_sets_rounding_step",
        ),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_marketplace_fee_sets_category_id", "marketplace_fee_sets", ["category_id"], unique=False
    )
    op.create_index(
        "ix_marketplace_fee_sets_platform_effective_from",
        "marketplace_fee_sets",
        ["platform", "effective_from"],
        unique=False,
    )
    op.create_table(
        "marketplace_fee_lines",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("fee_set_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("fee_group", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False),
        sa.Column("label", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
        sa.Column("fixed_amount", sa.BigInteger(), nullable=False),
        sa.Column("percent_bp", sa.Integer(), nullable=False),
        sa.Column("cap", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "fee_group IN ('promo', 'shipping', 'free_shipping', 'platform', 'misc', 'tax', 'additional_services')",
            name="ck_marketplace_fee_lines_fee_group",
        ),
        sa.CheckConstraint("cap IS NULL OR cap >= 0", name="ck_marketplace_fee_lines_cap"),
        sa.CheckConstraint(
            "percent_bp >= 0 AND percent_bp < 10000", name="ck_marketplace_fee_lines_percent_bp"
        ),
        sa.ForeignKeyConstraint(["fee_set_id"], ["marketplace_fee_sets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_marketplace_fee_lines_fee_set_id_position",
        "marketplace_fee_lines",
        ["fee_set_id", "position"],
        unique=False,
    )
    op.create_table(
        "marketplace_listings",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("listed_price", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "platform IN ('tiktok_shop', 'shopee', 'tokopedia', 'blibli', 'lazada')",
            name="ck_marketplace_listings_platform",
        ),
        sa.CheckConstraint(
            "listed_price IS NULL OR listed_price >= 0", name="ck_marketplace_listings_listed_price"
        ),
        sa.ForeignKeyConstraint(["variant_id"], ["product_variants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "variant_id", "platform", name="uq_marketplace_listings_variant_platform"
        ),
    )
    op.create_index(
        "ix_marketplace_listings_platform", "marketplace_listings", ["platform"], unique=False
    )
    _seed_menu()


def downgrade() -> None:
    _unseed_menu()
    op.drop_index("ix_marketplace_listings_platform", table_name="marketplace_listings")
    op.drop_table("marketplace_listings")
    op.drop_index(
        "ix_marketplace_fee_lines_fee_set_id_position", table_name="marketplace_fee_lines"
    )
    op.drop_table("marketplace_fee_lines")
    op.drop_index(
        "ix_marketplace_fee_sets_platform_effective_from", table_name="marketplace_fee_sets"
    )
    op.drop_index("ix_marketplace_fee_sets_category_id", table_name="marketplace_fee_sets")
    op.drop_table("marketplace_fee_sets")
