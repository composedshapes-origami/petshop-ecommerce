"""Orders, payments, addresses and sales events (R13, R15, R17, R18, A4-A6, D5, D8, D9)."""

import uuid
from datetime import datetime
from typing import Any, Literal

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
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.core.ids import new_id
from app.models.base import IdMixin, TimestampMixin, utcnow

OrderStatus = Literal[
    "pending_payment",
    "paid",
    "processing",
    "shipped",
    "delivered",
    "completed",
    "cancelled",
    "expired",
    "refunded",
]
ORDER_STATUSES: tuple[OrderStatus, ...] = (
    "pending_payment",
    "paid",
    "processing",
    "shipped",
    "delivered",
    "completed",
    "cancelled",
    "expired",
    "refunded",
)
PAID_STATUSES: tuple[OrderStatus, ...] = ("paid", "processing", "shipped", "delivered", "completed")
ShippingTier = Literal["sameday", "nextday", "regular", "cargo"]
StatusSource = Literal["admin", "webhook", "system", "customer"]


def _tz() -> DateTime:
    return DateTime(timezone=True)


def _money(nullable: bool = False) -> Any:
    return Field(
        default=None if nullable else 0,
        sa_column=Column(BigInteger, nullable=nullable, server_default=None if nullable else "0"),
    )


class Address(IdMixin, TimestampMixin, table=True):
    """A customer's saved address (R13). KiriminAja area ids for shipping cost lookups (D10)."""

    __tablename__ = "addresses"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_addresses_user_id", "user_id"),)

    user_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    )
    label: str = Field(default="", max_length=40)
    recipient: str = Field(max_length=120)
    phone: str = Field(max_length=32)
    province: str = Field(max_length=80)
    city: str = Field(max_length=80)
    district: str = Field(max_length=80)
    district_id: str | None = Field(default=None, max_length=20)
    province_id: str | None = Field(default=None, max_length=20)
    city_id: str | None = Field(default=None, max_length=20)
    postal_code: str = Field(max_length=10)
    street: str = Field(max_length=300)
    notes: str = Field(default="", max_length=200)
    is_default: bool = False


class Order(IdMixin, TimestampMixin, table=True):
    __tablename__ = "orders"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_orders_status_created_at", "status", "created_at"),
        Index("ix_orders_user_id_created_at", "user_id", "created_at"),
        Index("ix_orders_created_at", "created_at"),
        Index("ix_orders_payment_method", "payment_method"),
        Index("ix_orders_paid_at", "paid_at"),
        CheckConstraint(
            "status IN ('pending_payment', 'paid', 'processing', 'shipped', 'delivered', "
            "'completed', 'cancelled', 'expired', 'refunded')",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "total = subtotal - discount + shipping_cost - shipping_discount",
            name="ck_orders_total",
        ),
        CheckConstraint("total >= 0", name="ck_orders_total_non_negative"),
    )

    number: str = Field(sa_column=Column(String(20), unique=True, nullable=False))
    """<prefix>-YYMMDD-XXXX, e.g. PSH-261113-AB12 (D6). Also Midtrans' and KiriminAja's order_id."""
    user_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    )
    status: str = Field(default="pending_payment", max_length=20)
    subtotal: int = _money()
    discount: int = _money()
    shipping_cost: int = _money()
    shipping_discount: int = _money()
    total: int = _money()
    voucher_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("vouchers.id", ondelete="SET NULL"))
    )
    voucher_code: str | None = Field(default=None, max_length=40)
    shipping_address: dict[str, Any] = Field(
        default_factory=lambda: {}, sa_column=Column(JSONB, nullable=False)
    )
    """Checkout snapshot: recipient, phone, province, city, district, postal code, street."""
    shipping_tier: str | None = Field(default=None, max_length=10)
    courier_code: str | None = Field(default=None, max_length=20)
    courier_service: str | None = Field(default=None, max_length=40)
    """KiriminAja's service code (e.g. `3`), needed to book the pickup."""
    courier_service_name: str | None = Field(default=None, max_length=80)
    """What the customer picked, e.g. "SPX Economy". Older orders don't have it."""
    shipping_etd: str | None = Field(default=None, max_length=20)
    weight_grams: int = 0
    resi: str | None = Field(default=None, max_length=60)
    payment_method: str | None = Field(default=None, max_length=30)
    customer_note: str = Field(default="", max_length=500)
    snap_token: str | None = Field(default=None, max_length=100)
    """Midtrans Snap token (R15). The payment page reopens Snap with it."""
    snap_redirect_url: str | None = Field(default=None, max_length=300)
    admin_note: str = Field(default="", max_length=1000)
    expires_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    paid_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    shipped_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    delivered_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    completed_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    cancelled_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    refunded_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    # First-party ad attribution (R26, D42): the first UTM / click-ID landing of the last
    # 30 days, sent by the browser at checkout. For the owner's ads report only.
    utm_source: str | None = Field(default=None, max_length=100)
    utm_medium: str | None = Field(default=None, max_length=100)
    utm_campaign: str | None = Field(default=None, max_length=100)
    utm_term: str | None = Field(default=None, max_length=100)
    utm_content: str | None = Field(default=None, max_length=100)
    gclid: str | None = Field(default=None, max_length=255)
    fbclid: str | None = Field(default=None, max_length=255)
    ttclid: str | None = Field(default=None, max_length=255)
    landing_path: str | None = Field(default=None, max_length=200)
    attributed_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    """When the browser first landed with these tags."""


class OrderItem(IdMixin, table=True):
    """A snapshot of what was bought; product edits never change past orders."""

    __tablename__ = "order_items"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_order_items_order_id", "order_id"),
        Index("ix_order_items_variant_id", "variant_id"),
        CheckConstraint("quantity > 0", name="ck_order_items_quantity"),
    )

    order_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    )
    product_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    )
    variant_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
        )
    )
    category_id: uuid.UUID | None = Field(default=None, sa_column=Column(Uuid, nullable=True))
    product_name: str = Field(max_length=160)
    variant_name: str = Field(max_length=80)
    sku: str = Field(max_length=64)
    unit_price: int = _money()
    quantity: int
    line_total: int = _money()
    discount_share: int = _money()
    """This line's part of the order voucher discount (for net revenue reports)."""
    weight_grams: int


class OrderStatusHistory(IdMixin, table=True):
    """Every status change, with who and why (R18)."""

    __tablename__ = "order_status_history"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_order_status_history_order_id_created_at", "order_id", "created_at"),
    )

    order_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    )
    from_status: str | None = Field(default=None, max_length=20)
    to_status: str = Field(max_length=20)
    source: str = Field(max_length=10)
    user_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    note: str = Field(default="", max_length=500)
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class Payment(IdMixin, TimestampMixin, table=True):
    """One Midtrans transaction attempt for an order (R15, D8). Written only by the webhook."""

    __tablename__ = "payments"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_payments_order_id", "order_id"),
        Index("ix_payments_status_created_at", "status", "created_at"),
        Index("ix_payments_method", "method"),
    )

    order_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    )
    provider: str = Field(default="midtrans", max_length=20)
    transaction_id: str | None = Field(
        default=None, sa_column=Column(String(64), unique=True, nullable=True)
    )
    method: str | None = Field(default=None, max_length=30)
    """qris | credit_card | gopay | shopeepay | bca_va | bni_va | bri_va | mandiri_bill | permata_va
    """
    status: str = Field(default="pending", max_length=20)
    """Midtrans transaction_status (pending, settlement, capture, deny, expire, …)."""
    fraud_status: str | None = Field(default=None, max_length=20)
    gross_amount: int = _money()
    va_number: str | None = Field(default=None, max_length=40)
    paid_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    expires_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class PaymentNotification(IdMixin, table=True):
    """The raw Midtrans HTTP notification log (A5). Append-only."""

    __tablename__ = "payment_notifications"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_payment_notifications_order_id_received_at", "order_id", "received_at"),
        Index("ix_payment_notifications_received_at", "received_at"),
    )

    order_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("orders.id", ondelete="SET NULL"))
    )
    payment_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("payments.id", ondelete="SET NULL"))
    )
    order_number: str | None = Field(default=None, max_length=40)
    transaction_status: str | None = Field(default=None, max_length=20)
    signature_valid: bool = False
    status_api_checked: bool = False
    result: str = Field(default="received", max_length=20)
    """applied | duplicate | ignored | invalid_signature | unknown_order | error"""
    error: str | None = Field(default=None, max_length=300)
    payload: dict[str, Any] = Field(
        default_factory=lambda: {}, sa_column=Column(JSONB, nullable=False)
    )
    received_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class SalesEvent(SQLModel, table=True):
    """One row per order item when an order is paid; a negative row on refund (D5).

    A TimescaleDB hypertable on `time`; reports read continuous aggregates of it.
    """

    __tablename__ = "sales_events"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_sales_events_time", "time"),
        Index("ix_sales_events_variant_id_time", "variant_id", "time"),
        Index("ix_sales_events_order_id", "order_id"),
    )

    id: uuid.UUID = Field(default_factory=new_id, sa_column=Column(Uuid, primary_key=True))
    time: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), primary_key=True)
    )
    order_id: uuid.UUID = Field(sa_column=Column(Uuid, nullable=False))
    order_item_id: uuid.UUID = Field(sa_column=Column(Uuid, nullable=False))
    product_id: uuid.UUID = Field(sa_column=Column(Uuid, nullable=False))
    variant_id: uuid.UUID = Field(sa_column=Column(Uuid, nullable=False))
    category_id: uuid.UUID | None = Field(default=None, sa_column=Column(Uuid, nullable=True))
    quantity: int
    """Negative on refund."""
    gross: int = Field(sa_column=Column(BigInteger, nullable=False))
    """line_total (negative on refund)."""
    discount: int = Field(sa_column=Column(BigInteger, nullable=False))
    """This line's voucher discount share (negative on refund)."""
    is_first_of_order: bool = False
    """Exactly one row per order (and per refund) is true, so order counts sum cleanly."""
    order_total: int = Field(
        default=0, sa_column=Column(BigInteger, nullable=False, server_default="0")
    )
    """Order total incl. shipping on the first row only (negative on refund)."""
