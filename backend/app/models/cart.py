"""Server cart for logged-in customers (R8, R12, D7) and checkout rate limits (N2).

Guests keep their cart in the browser; it's merged in here after login.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlmodel import Field

from app.models.base import IdMixin, TimestampMixin, utcnow


class Cart(IdMixin, TimestampMixin, table=True):
    """One per customer, created on first use."""

    __tablename__ = "carts"  # pyright: ignore[reportAssignmentType]

    user_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
        )
    )


class CartItem(IdMixin, TimestampMixin, table=True):
    __tablename__ = "cart_items"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint("cart_id", "variant_id", name="uq_cart_items_cart_id_variant_id"),
        Index("ix_cart_items_variant_id", "variant_id"),
        CheckConstraint("quantity > 0", name="ck_cart_items_quantity"),
    )

    cart_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("carts.id", ondelete="CASCADE"), nullable=False)
    )
    variant_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False
        )
    )
    quantity: int
    price_seen: int = Field(sa_column=Column(BigInteger, nullable=False))
    """The price when the customer last added or changed this line, to flag price changes (R8)."""


class RateEvent(IdMixin, table=True):
    """One row per attempt of a rate-limited action, e.g. a failed voucher code (N2)."""

    __tablename__ = "rate_events"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_rate_events_key_created_at", "key", "created_at"),)

    key: str = Field(sa_column=Column(String(120), nullable=False))
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
