"""Cart, addresses, shipping options and checkout (R8, R12-R16, D7, D10)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.orders import OrderStatus, ShippingTier
from app.schemas.attribution import AttributionIn
from app.schemas.content import ProductImageRead

MAX_QTY = 99
"""Per line, same as the guest cart's MAX_QTY_PER_LINE."""

Qty = Annotated[int, Field(ge=1, le=MAX_QTY)]

# ---------------------------------------------------------------- cart

LineStatus = Literal["ok", "reduced", "out_of_stock", "unavailable"]
"""ok; reduced = fewer in stock than asked; out_of_stock; unavailable = no longer sold."""


class CartItemIn(BaseModel):
    variant_id: uuid.UUID
    quantity: Qty


class CartItemsIn(BaseModel):
    """The guest cart from the browser (D7), for preview and merge."""

    items: Annotated[list[CartItemIn], Field(max_length=100)]


class QuantityIn(BaseModel):
    quantity: Annotated[int, Field(ge=0, le=MAX_QTY)]
    """0 removes the line."""


class CartLine(BaseModel):
    variant_id: uuid.UUID
    product_id: uuid.UUID | None
    product_name: str
    product_slug: str | None
    variant_name: str
    sku: str
    image: ProductImageRead | None
    unit_price: int
    compare_at_price: int | None
    price_changed_from: int | None = None
    """The price when the customer added it, if it changed since (R8)."""
    quantity: int
    """What can be bought: the request capped at stock (0 when out of stock or unavailable)."""
    requested_quantity: int
    stock: int
    line_total: int
    weight_grams: int
    status: LineStatus


class CartRead(BaseModel):
    lines: list[CartLine]
    item_count: int
    """Units that can be bought."""
    subtotal: int
    weight_grams: int
    ready: bool
    """True when every line is `ok` and the cart isn't empty: checkout can go ahead."""


class CartAdjustment(BaseModel):
    variant_id: uuid.UUID
    name: str
    requested: int
    quantity: int
    reason: Literal["reduced", "out_of_stock", "unavailable"]


class MergeRead(BaseModel):
    cart: CartRead
    adjustments: list[CartAdjustment]


# ---------------------------------------------------------------- areas + addresses


class AreaRead(BaseModel):
    id: str
    name: str
    postal_code: str | None = None


Text = Annotated[str, StringConstraints(strip_whitespace=True)]


class AddressIn(BaseModel):
    """A new or edited address (R13). Names are replaced with the provider's own on save."""

    model_config = ConfigDict(extra="forbid")

    label: Annotated[Text, StringConstraints(max_length=40)] = ""
    recipient: Annotated[Text, StringConstraints(min_length=2, max_length=120)]
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+62\d{8,13}$")]
    """+62 and 8-13 digits, no spaces (R13)."""
    province_id: Annotated[str, StringConstraints(pattern=r"^\d{1,20}$")]
    city_id: Annotated[str, StringConstraints(pattern=r"^\d{1,20}$")]
    district_id: Annotated[str, StringConstraints(pattern=r"^\d{1,20}$")]
    postal_code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{5}$")]
    street: Annotated[Text, StringConstraints(min_length=5, max_length=300)]
    notes: Annotated[Text, StringConstraints(max_length=200)] = ""
    is_default: bool = False


class CustomerAddressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    recipient: str
    phone: str
    province: str
    province_id: str | None
    city: str
    city_id: str | None
    district: str
    district_id: str | None
    postal_code: str
    street: str
    notes: str
    is_default: bool


# ---------------------------------------------------------------- shipping options


class ShippingService(BaseModel):
    courier_code: str
    service_code: str
    service_name: str
    cost: int
    etd: str


class ShippingTierOption(BaseModel):
    tier: ShippingTier
    services: list[ShippingService]
    """Cheapest first."""


class ShippingOptionsRead(BaseModel):
    weight_grams: int
    tiers: list[ShippingTierOption]
    """Only tiers with at least one service (R16)."""


# ---------------------------------------------------------------- checkout


class ShippingChoice(BaseModel):
    tier: ShippingTier
    courier_code: Annotated[str, StringConstraints(max_length=20)]
    service_code: Annotated[str, StringConstraints(max_length=40)]


class QuoteIn(BaseModel):
    district_id: Annotated[str, StringConstraints(pattern=r"^\d{1,20}$")] | None = None
    shipping: ShippingChoice | None = None
    voucher_code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = (
        None
    )


class QuoteRead(BaseModel):
    subtotal: int
    discount: int
    shipping_cost: int
    shipping_discount: int
    total: int
    voucher_code: str | None
    voucher_error: str | None
    """A VOUCHER_* code when the voucher doesn't apply; the rest of the quote still holds."""


class CheckoutIn(BaseModel):
    """`address_id` (a saved address) or `address` (a new one), not both (R13)."""

    model_config = ConfigDict(extra="forbid")

    address_id: uuid.UUID | None = None
    address: AddressIn | None = None
    save_address: bool = False
    shipping: ShippingChoice
    voucher_code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = (
        None
    )
    note: Annotated[Text, StringConstraints(max_length=500)] = ""
    attribution: AttributionIn | None = None
    """First-touch UTM / click IDs from this browser (R26). Cleaned, never refused."""


class PaymentSession(BaseModel):
    """What the payment page needs to open Snap (R15)."""

    order_id: uuid.UUID
    snap_token: str | None
    snap_js_url: str | None
    """None with the fake gateway (local runs): the page shows test buttons instead."""
    client_key: str | None
    redirect_url: str | None


class CustomerOrderItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_name: str
    variant_name: str
    sku: str
    unit_price: int
    quantity: int
    line_total: int


class CustomerStatusEvent(BaseModel):
    """One step of the order's status timeline (P10, R18). Staff notes stay internal."""

    model_config = ConfigDict(from_attributes=True)

    to_status: OrderStatus
    created_at: datetime


class CustomerOrderRead(BaseModel):
    """A customer's own order (P8, P10). Status comes only from the server, never from Snap."""

    id: uuid.UUID
    number: str
    status: OrderStatus
    subtotal: int
    discount: int
    shipping_cost: int
    shipping_discount: int
    total: int
    voucher_code: str | None
    shipping_tier: str | None
    courier_code: str | None
    courier_service: str | None
    courier_service_name: str | None = None
    shipping_etd: str | None
    shipping_address: dict[str, str]
    payment_method: str | None
    resi: str | None = None
    items: list[CustomerOrderItem]
    created_at: datetime
    expires_at: datetime | None
    paid_at: datetime | None
    shipped_at: datetime | None = None
    delivered_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    refunded_at: datetime | None = None
    timeline: list[CustomerStatusEvent] = []


OrderGroup = Literal["all", "unpaid", "processing", "shipped", "done", "cancelled"]
"""The tabs on P10. Each groups statuses the customer thinks of as one (R18)."""


class CustomerOrderListItem(BaseModel):
    """One row of my order history (P10)."""

    id: uuid.UUID
    number: str
    status: OrderStatus
    item_count: int
    first_item: str
    """The first product's name, so the row says what was bought."""
    other_items: int
    """How many more lines the order has besides the first."""
    total: int
    courier_service_name: str | None
    courier_code: str | None
    resi: str | None
    created_at: datetime
    expires_at: datetime | None


class CheckoutRead(BaseModel):
    order: CustomerOrderRead
    payment: PaymentSession


class SimulatePaymentIn(BaseModel):
    """Local runs only (PAYMENT_GATEWAY=fake)."""

    status: Literal["settlement", "pending", "expire", "deny", "cancel"]
    payment_type: Literal["qris", "gopay", "shopeepay", "bank_transfer", "credit_card"] = "qris"


class JobResult(BaseModel):
    checked: int
    expired: int
    paid: int
