"""Marketplace channels: fee rates (R23), listings and SKU mapping (R24). D40."""

import uuid
from datetime import date, datetime
from typing import Literal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, TimestampMixin, utcnow

Platform = Literal["tiktok_shop", "shopee", "tokopedia", "blibli", "lazada"]
PLATFORMS: tuple[Platform, ...] = ("tiktok_shop", "shopee", "tokopedia", "blibli", "lazada")
PLATFORM_LABELS: dict[str, str] = {
    "tiktok_shop": "TikTok Shop",
    "shopee": "Shopee",
    "tokopedia": "Tokopedia",
    "blibli": "Blibli",
    "lazada": "Lazada",
}
_PLATFORM_CHECK = "platform IN ('tiktok_shop', 'shopee', 'tokopedia', 'blibli', 'lazada')"


class MarketplaceFeeSet(IdMixin, TimestampMixin, table=True):
    """One platform's fees for a category and seller program, from a date (R23).

    Rates are data, not code: platforms change them often (D40). A new rate is a
    new set with a later `effective_from`, so older ones stay as history.
    """

    __tablename__ = "marketplace_fee_sets"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_marketplace_fee_sets_platform_effective_from", "platform", "effective_from"),
        Index("ix_marketplace_fee_sets_category_id", "category_id"),
        CheckConstraint(_PLATFORM_CHECK, name="ck_marketplace_fee_sets_platform"),
        CheckConstraint(
            "percent_base IN ('after_seller_voucher', 'price')",
            name="ck_marketplace_fee_sets_percent_base",
        ),
        CheckConstraint(
            "rounding_step >= 0 AND rounding_step <= 100000",
            name="ck_marketplace_fee_sets_rounding_step",
        ),
    )

    platform: str = Field(max_length=16)
    name: str = Field(max_length=120)
    category_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(Uuid, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True),
    )
    """Our category (or its parent). None = every category."""
    seller_program: str = Field(default="", max_length=120)
    """E.g. "Gratis Ongkir XTRA + Promo XTRA+". Shown with every price that used the set."""
    effective_from: date = Field(sa_column=Column(Date, nullable=False))
    percent_base: str = Field(default="after_seller_voucher", max_length=24)
    """What percentages are charged on: the price after the seller's voucher (Shopee), or the
    full price."""
    rounding_step: int = 0
    """Round recommended prices up to a multiple of this (Rp 100, Rp 500). 0 = off."""
    notes: str = Field(default="", max_length=500)


class MarketplaceFeeLine(IdMixin, table=True):
    """One cost line of a fee set: a fixed Rp amount, a % of the base, or both."""

    __tablename__ = "marketplace_fee_lines"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_marketplace_fee_lines_fee_set_id_position", "fee_set_id", "position"),
        CheckConstraint(
            "fee_group IN ('promo', 'shipping', 'free_shipping', 'platform', 'misc', 'tax', "
            "'additional_services')",
            name="ck_marketplace_fee_lines_fee_group",
        ),
        CheckConstraint(
            "percent_bp >= 0 AND percent_bp < 10000", name="ck_marketplace_fee_lines_percent_bp"
        ),
        CheckConstraint("cap IS NULL OR cap >= 0", name="ck_marketplace_fee_lines_cap"),
    )

    fee_set_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("marketplace_fee_sets.id", ondelete="CASCADE"), nullable=False
        )
    )
    position: int = 0
    fee_group: str = Field(max_length=24)
    label: str = Field(max_length=80)
    """The platform's own name, e.g. "Biaya Administrasi"."""
    fixed_amount: int = Field(default=0, sa_column=Column(BigInteger, nullable=False))
    percent_bp: int = 0
    """Basis points: 950 = 9.50 %."""
    cap: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))


def _tz() -> DateTime:
    return DateTime(timezone=True)


class MarketplaceListing(IdMixin, TimestampMixin, table=True):
    """One platform SKU, mapped to our variant or not yet (R24), plus its listed price (R23).

    A row can also exist for a variant before its platform SKU is known, to hold the listed
    price; mapping that SKU later merges the two.
    """

    __tablename__ = "marketplace_listings"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint("variant_id", "platform", name="uq_marketplace_listings_variant_platform"),
        UniqueConstraint("platform", "platform_sku", name="uq_marketplace_listings_platform_sku"),
        Index("ix_marketplace_listings_platform", "platform"),
        CheckConstraint(_PLATFORM_CHECK, name="ck_marketplace_listings_platform"),
        CheckConstraint(
            "listed_price IS NULL OR listed_price >= 0",
            name="ck_marketplace_listings_listed_price",
        ),
    )

    variant_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid, ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=True
        ),
    )
    """None = a platform SKU nobody has linked yet (listed for the admin to map)."""
    platform: str = Field(sa_column=Column(String(16), nullable=False))
    platform_sku: str | None = Field(default=None, sa_column=Column(String(100), nullable=True))
    platform_item_id: str | None = Field(default=None, max_length=100)
    name: str = Field(default="", max_length=255)
    """The platform's product name, to help mapping."""
    listed_price: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    """The price on the platform now, typed by staff until connectors read it (R23 warning)."""
    listed_stock: int | None = None
    """What the platform shows as stock, from the last sync or push."""
    synced_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


ConnectionStatus = Literal["not_connected", "connected", "expired", "error"]


class MarketplaceConnection(IdMixin, TimestampMixin, table=True):
    """One per platform, linked once by the SUPERADMIN through the platform's own flow (R24).

    Tokens are encrypted at rest (D44); the fake's are made up.
    """

    __tablename__ = "marketplace_connections"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint("platform", name="uq_marketplace_connections_platform"),
        CheckConstraint(_PLATFORM_CHECK, name="ck_marketplace_connections_platform"),
        CheckConstraint(
            "status IN ('not_connected', 'connected', 'expired', 'error')",
            name="ck_marketplace_connections_status",
        ),
    )

    platform: str = Field(max_length=16)
    status: str = Field(default="not_connected", max_length=16)
    shop_id: str | None = Field(default=None, max_length=100)
    shop_name: str | None = Field(default=None, max_length=200)
    connected_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    connected_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    orders_synced_until: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    """The newest platform `updated_at` imported; the next sync asks from here."""
    last_sync_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    last_error: str | None = Field(default=None, max_length=300)
    last_error_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    secrets_enc: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    """Access/refresh tokens or the seller's API key, encrypted (core/crypto.py, D44)."""
    access_expires_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    refresh_expires_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    extra: dict[str, str] = Field(
        default_factory=lambda: {}, sa_column=Column(JSONB, nullable=False, server_default="{}")
    )
    """Non-secret ids the connector needs: shop_id, shop_cipher, seller code, username."""
    oauth_state_hash: str | None = Field(default=None, max_length=64, index=True)
    """SHA-256 of the pending authorisation's `state`, single use."""
    oauth_state_expires_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    oauth_user_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid,
            ForeignKey(
                "users.id",
                ondelete="SET NULL",
                name="fk_marketplace_connections_oauth_user_id_users",
            ),
        ),
    )
    """The SUPERADMIN who started the pending authorisation."""


MarketplaceOrderStatus = Literal["unpaid", "paid", "shipped", "completed", "cancelled", "returned"]


class MarketplaceOrder(IdMixin, TimestampMixin, table=True):
    """An order imported from a platform (R24). Its sales reduce our stock (D9)."""

    __tablename__ = "marketplace_orders"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint(
            "platform", "platform_order_id", name="uq_marketplace_orders_platform_order_id"
        ),
        Index("ix_marketplace_orders_ordered_at", "ordered_at"),
        Index("ix_marketplace_orders_platform_ordered_at", "platform", "ordered_at"),
        CheckConstraint(_PLATFORM_CHECK, name="ck_marketplace_orders_platform"),
        CheckConstraint(
            "status IN ('unpaid', 'paid', 'shipped', 'completed', 'cancelled', 'returned')",
            name="ck_marketplace_orders_status",
        ),
    )

    platform: str = Field(max_length=16)
    platform_order_id: str = Field(max_length=100)
    status: str = Field(max_length=16)
    ordered_at: datetime = Field(sa_type=_tz())  # pyright: ignore[reportArgumentType]
    platform_updated_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    total: int = Field(default=0, sa_column=Column(BigInteger, nullable=False))


class MarketplaceOrderItem(IdMixin, table=True):
    __tablename__ = "marketplace_order_items"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_marketplace_order_items_order_id", "order_id"),
        Index("ix_marketplace_order_items_variant_id", "variant_id"),
        Index("ix_marketplace_order_items_platform_sku", "platform_sku"),
        CheckConstraint("quantity > 0", name="ck_marketplace_order_items_quantity"),
        CheckConstraint(
            "stock_applied >= 0 AND stock_short >= 0", name="ck_marketplace_order_items_stock"
        ),
    )

    order_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("marketplace_orders.id", ondelete="CASCADE"), nullable=False
        )
    )
    platform_sku: str = Field(max_length=100)
    platform_item_id: str | None = Field(default=None, max_length=100)
    name: str = Field(default="", max_length=255)
    variant_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid, ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True
        ),
    )
    """None until the platform SKU is mapped; mapping it then takes the stock."""
    quantity: int
    unit_price: int = Field(default=0, sa_column=Column(BigInteger, nullable=False))
    stock_applied: int = 0
    """Units taken off our stock for this line right now (0 after a cancel or return)."""
    stock_short: int = 0
    """Units sold on the platform that we didn't have (oversold). Flagged in A19."""


class MarketplaceSettings(SQLModel, table=True):
    """A single row (id = 1): replenishment settings (R24)."""

    __tablename__ = "marketplace_settings"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_marketplace_settings_singleton"),
        CheckConstraint(
            "sales_window_days >= 7 AND sales_window_days <= 365",
            name="ck_marketplace_settings_sales_window_days",
        ),
        CheckConstraint(
            "reminder_days >= 0 AND reminder_days <= 90",
            name="ck_marketplace_settings_reminder_days",
        ),
    )

    id: int = Field(default=1, primary_key=True)
    sales_window_days: int = 28
    """Average daily sales over this many days, across all channels."""
    reminder_days: int = 7
    """Remind on the dashboard this many days before the reorder date."""
    updated_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
