"""Catalog: categories, products, variants, stock movements (R1-R4, A1-A3, D9, D16)."""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field

from app.models.base import IdMixin, TimestampMixin, utcnow

PetType = Literal["dog", "cat", "both"]
StockReason = Literal[
    "restock", "adjustment", "reserve", "release", "sale", "return", "cancel", "marketplace_sale"
]


def _tz() -> DateTime:
    return DateTime(timezone=True)


class Category(IdMixin, TimestampMixin, table=True):
    """Two levels at most (R3)."""

    __tablename__ = "categories"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_categories_parent_id_position", "parent_id", "position"),
        CheckConstraint("pet_type IN ('dog', 'cat', 'both')", name="ck_categories_pet_type"),
    )

    name: str = Field(max_length=80)
    slug: str = Field(sa_column=Column(String(120), unique=True, nullable=False))
    parent_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(Uuid, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=True),
    )
    pet_type: str | None = Field(default=None, max_length=8)
    position: int = 0
    description: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    is_active: bool = True
    seo_title: str | None = Field(default=None, max_length=70)
    meta_description: str | None = Field(default=None, max_length=160)


class Product(IdMixin, TimestampMixin, table=True):
    __tablename__ = "products"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_products_category_id", "category_id"),
        Index("ix_products_is_active_deleted_at", "is_active", "deleted_at"),
        Index("ix_products_created_at", "created_at"),
        Index("ix_products_brand", "brand"),
        Index("ix_products_tags", "tags", postgresql_using="gin"),
        CheckConstraint("pet_type IN ('dog', 'cat', 'both')", name="ck_products_pet_type"),
        CheckConstraint(
            "warranty_months >= 0 AND warranty_months <= 600", name="ck_products_warranty_months"
        ),
    )

    name: str = Field(max_length=160)
    slug: str = Field(sa_column=Column(String(120), unique=True, nullable=False))
    description: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    """Sanitised HTML (D30)."""
    short_description: str = Field(default="", max_length=300)
    brand: str | None = Field(default=None, max_length=80)
    category_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(Uuid, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=True),
    )
    pet_type: str = Field(default="both", max_length=8)
    tags: list[str] = Field(
        default_factory=lambda: [],
        sa_column=Column(ARRAY(String(40)), nullable=False, server_default="{}"),
    )
    seo_title: str | None = Field(default=None, max_length=70)
    meta_description: str | None = Field(default=None, max_length=160)
    is_active: bool = False
    """False = draft."""
    warranty_months: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    """0 = no warranty. Data retention can't be shorter than the longest one (R25)."""
    deleted_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class ProductVariant(IdMixin, TimestampMixin, table=True):
    """Every product has ≥ 1 variant (R2). Stock changes only via services/stock.py (D9)."""

    __tablename__ = "product_variants"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_product_variants_product_id_position", "product_id", "position"),
        CheckConstraint("price >= 0", name="ck_product_variants_price"),
        CheckConstraint(
            "compare_at_price IS NULL OR compare_at_price > price",
            name="ck_product_variants_compare_at_price",
        ),
        CheckConstraint("stock >= 0", name="ck_product_variants_stock"),
        CheckConstraint("weight_grams > 0", name="ck_product_variants_weight"),
    )

    product_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    )
    sku: str = Field(sa_column=Column(String(64), unique=True, nullable=False))
    name: str = Field(default="Default", max_length=80)
    """Size and/or flavour, e.g. "200 g · Ayam"."""
    price: int = Field(sa_column=Column(BigInteger, nullable=False))
    """Integer rupiah (D16)."""
    compare_at_price: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    cost_price: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    """Admin-only, never in public schemas (D29)."""
    weight_grams: int
    stock: int = 0
    low_stock_threshold: int = 5
    reorder_point: int | None = None
    """Minimum stock to reorder at (R24). None = use `low_stock_threshold`."""
    lead_time_days: int | None = None
    """Supplier lead time in days (R24). None = reorder on the day stock hits the minimum."""
    position: int = 0
    is_active: bool = True
    image_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid,
            ForeignKey("media.id", ondelete="SET NULL", name="fk_product_variants_image_id_media"),
        ),
    )
    """Optional variant photo (R2); falls back to the product cover."""
    deleted_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class StockMovement(IdMixin, table=True):
    """Every stock change, append-only (R4, D9)."""

    __tablename__ = "stock_movements"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_stock_movements_variant_id_created_at", "variant_id", "created_at"),
        Index("ix_stock_movements_created_at", "created_at"),
        CheckConstraint(
            "reason IN ('restock', 'adjustment', 'reserve', 'release', 'sale', 'return', 'cancel', "
            "'marketplace_sale')",
            name="ck_stock_movements_reason",
        ),
    )

    variant_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False
        )
    )
    delta: int
    stock_after: int
    reason: str = Field(max_length=16)
    note: str = Field(default="", max_length=300)
    user_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    order_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid,
            ForeignKey("orders.id", ondelete="SET NULL", name="fk_stock_movements_order_id_orders"),
            nullable=True,
            index=True,
        ),
    )
    marketplace_order_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid,
            ForeignKey(
                "marketplace_orders.id",
                ondelete="SET NULL",
                name="fk_stock_movements_marketplace_order_id_marketplace_orders",
            ),
            nullable=True,
            index=True,
        ),
    )
    """Set on `marketplace_sale` and its cancel/return (R24)."""
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
