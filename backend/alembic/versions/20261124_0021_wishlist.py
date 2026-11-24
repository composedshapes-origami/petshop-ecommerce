"""Server wishlist (P16, R7): one row per customer and product.

Revision ID: 0021
Revises: 0020
Create Date: 2026-11-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "wishlist_items",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("product_id", sa.Uuid(), sa.ForeignKey("products.id", ondelete="CASCADE")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "product_id"),
    )
    op.create_index(
        "ix_wishlist_items_user_id_created_at", "wishlist_items", ["user_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_wishlist_items_user_id_created_at", table_name="wishlist_items")
    op.drop_table("wishlist_items")
