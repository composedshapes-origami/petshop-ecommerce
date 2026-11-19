"""Marketplace channels: fee rates (R23), listings and SKU mapping (R24). D40."""

import uuid
from datetime import date
from typing import Literal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlmodel import Field

from app.models.base import IdMixin, TimestampMixin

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


class MarketplaceListing(IdMixin, TimestampMixin, table=True):
    """Our variant on one platform: its listed price (R23) and SKU mapping (R24)."""

    __tablename__ = "marketplace_listings"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint("variant_id", "platform", name="uq_marketplace_listings_variant_platform"),
        Index("ix_marketplace_listings_platform", "platform"),
        CheckConstraint(_PLATFORM_CHECK, name="ck_marketplace_listings_platform"),
        CheckConstraint(
            "listed_price IS NULL OR listed_price >= 0",
            name="ck_marketplace_listings_listed_price",
        ),
    )

    variant_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False
        )
    )
    platform: str = Field(sa_column=Column(String(16), nullable=False))
    listed_price: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    """The price on the platform now, typed by staff until connectors read it (R23 warning)."""
