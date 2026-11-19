"""Marketplace channels and stock (R24, A19, D40, D9).

- `marketplace_connections`: one per platform, linked by the SUPERADMIN.
- `marketplace_orders` + `marketplace_order_items`: imported platform orders. Mapped lines
  take our stock through services/stock.py.
- `marketplace_listings` gains the platform SKU (mapping), name, listed stock and sync time;
  `variant_id` becomes nullable so unmapped platform SKUs can be listed.
- `stock_movements`: reason `marketplace_sale`, and `marketplace_order_id`.
- `product_variants`: `reorder_point` (minimum stock) and `lead_time_days`.
- `marketplace_settings`: one row, sales window 28 days, reminders 7 days ahead.
- Admin menu: "Kanal & Stok" (`/admin/marketplace`) in the Marketplace group.

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-19
"""

import uuid
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REASONS_OLD = (
    "reason IN ('restock', 'adjustment', 'reserve', 'release', 'sale', 'return', 'cancel')"
)
REASONS_NEW = (
    "reason IN ('restock', 'adjustment', 'reserve', 'release', 'sale', 'return', 'cancel', "
    "'marketplace_sale')"
)

# Same shape as 0015 (tests/factories.py seeds from here).
SIBLING_URL = "/admin/marketplace/pricing"
ADMIN_NODES: list[Any] = [("Kanal & Stok", "/admin/marketplace", None, "marketplace")]


def _seed_menu() -> None:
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


def upgrade() -> None:
    op.create_table(
        "marketplace_orders",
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
        sa.Column(
            "platform_order_id", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False
        ),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("platform_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "platform IN ('tiktok_shop', 'shopee', 'tokopedia', 'blibli', 'lazada')",
            name="ck_marketplace_orders_platform",
        ),
        sa.CheckConstraint(
            "status IN ('unpaid', 'paid', 'shipped', 'completed', 'cancelled', 'returned')",
            name="ck_marketplace_orders_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "platform", "platform_order_id", name="uq_marketplace_orders_platform_order_id"
        ),
    )
    op.create_index(
        "ix_marketplace_orders_ordered_at", "marketplace_orders", ["ordered_at"], unique=False
    )
    op.create_index(
        "ix_marketplace_orders_platform_ordered_at",
        "marketplace_orders",
        ["platform", "ordered_at"],
        unique=False,
    )
    op.create_table(
        "marketplace_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sales_window_days", sa.Integer(), nullable=False),
        sa.Column("reminder_days", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_marketplace_settings_singleton"),
        sa.CheckConstraint(
            "reminder_days >= 0 AND reminder_days <= 90",
            name="ck_marketplace_settings_reminder_days",
        ),
        sa.CheckConstraint(
            "sales_window_days >= 7 AND sales_window_days <= 365",
            name="ck_marketplace_settings_sales_window_days",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "marketplace_connections",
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
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("shop_id", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column("shop_name", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True),
        sa.Column("connected_by", sa.Uuid(), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("orders_synced_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sqlmodel.sql.sqltypes.AutoString(length=300), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "platform IN ('tiktok_shop', 'shopee', 'tokopedia', 'blibli', 'lazada')",
            name="ck_marketplace_connections_platform",
        ),
        sa.CheckConstraint(
            "status IN ('not_connected', 'connected', 'expired', 'error')",
            name="ck_marketplace_connections_status",
        ),
        sa.ForeignKeyConstraint(["connected_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("platform", name="uq_marketplace_connections_platform"),
    )
    op.create_table(
        "marketplace_order_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("platform_sku", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("platform_item_id", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.BigInteger(), nullable=False),
        sa.Column("stock_applied", sa.Integer(), nullable=False),
        sa.Column("stock_short", sa.Integer(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_marketplace_order_items_quantity"),
        sa.CheckConstraint(
            "stock_applied >= 0 AND stock_short >= 0", name="ck_marketplace_order_items_stock"
        ),
        sa.ForeignKeyConstraint(["order_id"], ["marketplace_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["variant_id"], ["product_variants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_marketplace_order_items_order_id", "marketplace_order_items", ["order_id"], unique=False
    )
    op.create_index(
        "ix_marketplace_order_items_platform_sku",
        "marketplace_order_items",
        ["platform_sku"],
        unique=False,
    )
    op.create_index(
        "ix_marketplace_order_items_variant_id",
        "marketplace_order_items",
        ["variant_id"],
        unique=False,
    )
    op.add_column(
        "marketplace_listings", sa.Column("platform_sku", sa.String(length=100), nullable=True)
    )
    op.add_column(
        "marketplace_listings",
        sa.Column("platform_item_id", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
    )
    op.add_column(
        "marketplace_listings",
        sa.Column(
            "name", sqlmodel.sql.sqltypes.AutoString(length=255), server_default="", nullable=False
        ),
    )
    op.alter_column("marketplace_listings", "name", server_default=None)
    op.add_column("marketplace_listings", sa.Column("listed_stock", sa.Integer(), nullable=True))
    op.add_column(
        "marketplace_listings", sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.alter_column("marketplace_listings", "variant_id", existing_type=sa.UUID(), nullable=True)
    op.create_unique_constraint(
        "uq_marketplace_listings_platform_sku", "marketplace_listings", ["platform", "platform_sku"]
    )
    op.add_column("product_variants", sa.Column("reorder_point", sa.Integer(), nullable=True))
    op.add_column("product_variants", sa.Column("lead_time_days", sa.Integer(), nullable=True))
    op.add_column("stock_movements", sa.Column("marketplace_order_id", sa.Uuid(), nullable=True))
    op.create_index(
        op.f("ix_stock_movements_marketplace_order_id"),
        "stock_movements",
        ["marketplace_order_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_stock_movements_marketplace_order_id_marketplace_orders",
        "stock_movements",
        "marketplace_orders",
        ["marketplace_order_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_constraint("ck_stock_movements_reason", "stock_movements", type_="check")
    op.create_check_constraint("ck_stock_movements_reason", "stock_movements", REASONS_NEW)
    op.execute(
        "INSERT INTO marketplace_settings (id, sales_window_days, reminder_days) VALUES (1, 28, 7)"
    )
    _seed_menu()


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM menu_nodes WHERE menu_key = 'admin' AND url = :u").bindparams(
            u=ADMIN_NODES[0][1]
        )
    )
    # Keep the balance history, under a reason the old constraint knows.
    op.execute("UPDATE stock_movements SET reason = 'adjustment' WHERE reason = 'marketplace_sale'")
    op.drop_constraint("ck_stock_movements_reason", "stock_movements", type_="check")
    op.create_check_constraint("ck_stock_movements_reason", "stock_movements", REASONS_OLD)
    op.execute("DELETE FROM marketplace_listings WHERE variant_id IS NULL")
    op.drop_constraint(
        "fk_stock_movements_marketplace_order_id_marketplace_orders",
        "stock_movements",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_stock_movements_marketplace_order_id"), table_name="stock_movements")
    op.drop_column("stock_movements", "marketplace_order_id")
    op.drop_column("product_variants", "lead_time_days")
    op.drop_column("product_variants", "reorder_point")
    op.drop_constraint(
        "uq_marketplace_listings_platform_sku", "marketplace_listings", type_="unique"
    )
    op.alter_column("marketplace_listings", "variant_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("marketplace_listings", "synced_at")
    op.drop_column("marketplace_listings", "listed_stock")
    op.drop_column("marketplace_listings", "name")
    op.drop_column("marketplace_listings", "platform_item_id")
    op.drop_column("marketplace_listings", "platform_sku")
    op.drop_index("ix_marketplace_order_items_variant_id", table_name="marketplace_order_items")
    op.drop_index("ix_marketplace_order_items_platform_sku", table_name="marketplace_order_items")
    op.drop_index("ix_marketplace_order_items_order_id", table_name="marketplace_order_items")
    op.drop_table("marketplace_order_items")
    op.drop_table("marketplace_connections")
    op.drop_table("marketplace_settings")
    op.drop_index("ix_marketplace_orders_platform_ordered_at", table_name="marketplace_orders")
    op.drop_index("ix_marketplace_orders_ordered_at", table_name="marketplace_orders")
    op.drop_table("marketplace_orders")
