"""Shipping provider webhooks (D10)."""

from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, utcnow


class ShippingNotification(IdMixin, table=True):
    """The raw KiriminAja webhook log. Append-only.

    Rows are stored only after the Bearer key checks out. Applying them to
    orders comes in M4, and each one is re-checked with the tracking API first.
    """

    __tablename__ = "shipping_notifications"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_shipping_notifications_received_at", "received_at"),)

    provider: str = Field(default="kiriminaja", max_length=20)
    event: str = Field(max_length=40)
    """KiriminAja's `method`, e.g. `processed_packages`, `shipped_packages`."""
    order_ids: list[str] = Field(
        default_factory=lambda: [], sa_column=Column(JSONB, nullable=False)
    )
    """Our order IDs found in the payload (`PSH-YYMMDD-XXXX`, D6), for lookups."""
    awbs: list[str] = Field(default_factory=lambda: [], sa_column=Column(JSONB, nullable=False))
    result: str = Field(default="received", max_length=20)
    """received (M4 adds applied | duplicate | unknown_order | error)"""
    payload: dict[str, Any] = Field(
        default_factory=lambda: {}, sa_column=Column(JSONB, nullable=False)
    )
    received_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class ShippingCache(SQLModel, table=True):
    """Cached provider answers: coverage areas and rates (R16: rates for 6 hours).

    In the database rather than in memory, so every API replica and the
    Render demo (which sleeps and loses memory) share it.
    """

    __tablename__ = "shipping_cache"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_shipping_cache_expires_at", "expires_at"),)

    key: str = Field(sa_column=Column(String(200), primary_key=True))
    """e.g. `rates:kiriminaja:<origin>:<destination>:<grams>` or `areas:kiriminaja:city:31`."""
    data: Any = Field(default=None, sa_column=Column(JSONB, nullable=False))
    expires_at: datetime = Field(
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
