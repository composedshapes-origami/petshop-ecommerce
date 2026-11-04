"""Vouchers (R14, A7). Redemptions are written by checkout (M4); usage counts are locked."""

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
    Uuid,
)
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, TimestampMixin, utcnow

VoucherType = Literal["percentage", "fixed", "free_shipping"]


def _tz() -> DateTime:
    return DateTime(timezone=True)


class Voucher(IdMixin, TimestampMixin, table=True):
    __tablename__ = "vouchers"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint(
            "type IN ('percentage', 'fixed', 'free_shipping')", name="ck_vouchers_type"
        ),
        CheckConstraint(
            "(type <> 'percentage') OR (value BETWEEN 1 AND 100)", name="ck_vouchers_percentage"
        ),
        CheckConstraint("value >= 0", name="ck_vouchers_value"),
        CheckConstraint("used_count >= 0", name="ck_vouchers_used_count"),
        CheckConstraint(
            "ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at", name="ck_vouchers_window"
        ),
        Index("ix_vouchers_is_active_starts_at_ends_at", "is_active", "starts_at", "ends_at"),
    )

    code: str = Field(sa_column=Column(String(40), unique=True, nullable=False))
    """Stored upper-case."""
    name: str = Field(max_length=120)
    description: str = Field(default="", max_length=500)
    type: str = Field(max_length=16)
    value: int = Field(sa_column=Column(BigInteger, nullable=False))
    """Percent (1-100) for `percentage`, rupiah for `fixed`; unused for `free_shipping`."""
    max_discount: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    """Cap in rupiah for `percentage` and `free_shipping`."""
    min_subtotal: int = Field(
        default=0, sa_column=Column(BigInteger, nullable=False, server_default="0")
    )
    starts_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    ends_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    usage_limit: int | None = None
    per_customer_limit: int | None = 1
    first_order_only: bool = False
    is_active: bool = True
    show_on_shop: bool = False
    """Codes are never listed publicly unless this is set (R22)."""
    used_count: int = 0


class VoucherProduct(SQLModel, table=True):
    __tablename__ = "voucher_products"  # pyright: ignore[reportAssignmentType]

    voucher_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("vouchers.id", ondelete="CASCADE"), primary_key=True)
    )
    product_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("products.id", ondelete="CASCADE"), primary_key=True, index=True
        )
    )


class VoucherCategory(SQLModel, table=True):
    __tablename__ = "voucher_categories"  # pyright: ignore[reportAssignmentType]

    voucher_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("vouchers.id", ondelete="CASCADE"), primary_key=True)
    )
    category_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True, index=True
        )
    )


class VoucherRedemption(IdMixin, table=True):
    """One per order that used a voucher. Written by checkout in the same transaction."""

    __tablename__ = "voucher_redemptions"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_voucher_redemptions_voucher_id_created_at", "voucher_id", "created_at"),
        Index("ix_voucher_redemptions_voucher_id_user_id", "voucher_id", "user_id"),
    )

    voucher_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False)
    )
    user_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    )
    order_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            Uuid,
            ForeignKey(
                "orders.id", ondelete="CASCADE", name="fk_voucher_redemptions_order_id_orders"
            ),
            nullable=True,
            unique=True,
        ),
    )
    discount_amount: int = Field(sa_column=Column(BigInteger, nullable=False))
    revoked_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    """Set when the order expires or is cancelled, so the use is given back."""
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
