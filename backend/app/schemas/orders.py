"""Orders, payments and customers (A4-A6)."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.orders import OrderStatus
from app.schemas.attribution import AttributionRead

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
AdminOrderStatus = Literal["processing", "delivered", "completed"]
"""Statuses staff set directly. `paid` and `expired` never (D8, D9); `shipped`, `cancelled`
and `refunded` have their own endpoints because they need more input."""


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID
    product_name: str
    variant_name: str
    sku: str
    unit_price: int
    quantity: int
    line_total: int
    discount_share: int
    weight_grams: int


class StatusHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_status: str | None
    to_status: str
    source: str
    user_id: uuid.UUID | None
    user_email: str | None = None
    note: str
    created_at: datetime


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    order_number: str | None = None
    provider: str
    transaction_id: str | None
    method: str | None
    status: str
    fraud_status: str | None
    gross_amount: int
    va_number: str | None
    paid_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID | None
    payment_id: uuid.UUID | None
    order_number: str | None
    transaction_status: str | None
    signature_valid: bool
    status_api_checked: bool
    result: str
    error: str | None
    payload: dict[str, Any]
    received_at: datetime


class OrderListItem(BaseModel):
    id: uuid.UUID
    number: str
    status: OrderStatus
    customer_email: str
    customer_name: str | None
    item_count: int
    total: int
    payment_method: str | None
    shipping_tier: str | None
    courier_code: str | None
    resi: str | None
    created_at: datetime
    paid_at: datetime | None


class OrderRead(BaseModel):
    id: uuid.UUID
    number: str
    status: OrderStatus
    user_id: uuid.UUID
    customer_email: str
    customer_name: str | None
    customer_phone: str | None
    subtotal: int
    discount: int
    shipping_cost: int
    shipping_discount: int
    total: int
    voucher_code: str | None
    shipping_address: dict[str, Any]
    shipping_tier: str | None
    courier_code: str | None
    courier_service: str | None
    courier_service_name: str | None = None
    shipping_etd: str | None
    weight_grams: int
    resi: str | None
    payment_method: str | None
    customer_note: str
    admin_note: str
    expires_at: datetime | None
    paid_at: datetime | None
    shipped_at: datetime | None
    delivered_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    refunded_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemRead]
    history: list[StatusHistoryRead]
    payments: list[PaymentRead]
    allowed_actions: list[str]
    attribution: AttributionRead | None = None
    """Where the customer first came from (R26); None for direct or older orders."""
    """What staff can do next: processing, ship, delivered, completed, cancel, refund."""


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    to: AdminOrderStatus
    note: Note = ""


class ShipBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resi: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=4, max_length=60, pattern=r"^[A-Za-z0-9-]+$"
        ),
    ]
    courier_code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = (
        None
    )
    note: Note = ""


class CancelBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class RefundBody(BaseModel):
    """Marks a refund done in the Midtrans dashboard (A4). Optionally restocks returned goods."""

    model_config = ConfigDict(extra="forbid")

    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    restock: bool = False


class AdminNoteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class PackingSlip(BaseModel):
    number: str
    created_at: datetime
    store_name: str
    ship_to: dict[str, Any]
    courier_code: str | None
    courier_service: str | None
    courier_service_name: str | None = None
    resi: str | None
    weight_grams: int
    items: list[OrderItemRead]
    customer_note: str


OrderSort = Literal["newest", "oldest", "total_desc", "total_asc"]


# ---------------------------------------------------------------- customers


class AddressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    recipient: str
    phone: str
    province: str
    city: str
    district: str
    postal_code: str
    street: str
    notes: str
    is_default: bool


class CustomerListItem(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    phone: str | None
    is_active: bool
    order_count: int
    total_spend: int
    last_order_at: datetime | None
    created_at: datetime


class CustomerRead(CustomerListItem):
    average_order_value: int
    refunded_count: int
    addresses: list[AddressRead]
    recent_orders: list[OrderListItem]


CustomerSort = Literal["newest", "spend_desc", "last_order_desc", "orders_desc", "email"]
