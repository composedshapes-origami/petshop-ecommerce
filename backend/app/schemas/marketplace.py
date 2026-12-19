"""Marketplace schemas: fee rates and pricing (R23), channels and stock (R24). Rupiah ints (D16)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.marketplace import Platform
from app.schemas.common import PageParams
from app.services.pricing_math import FeeGroup, PercentBase

Rupiah = Annotated[int, Field(ge=0, le=1_000_000_000)]
SignedRupiah = Annotated[int, Field(ge=-1_000_000_000, le=1_000_000_000)]
Bp = Annotated[int, Field(ge=0, le=9_999)]
"""Basis points: 950 = 9.50 %."""
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]

# ---------------------------------------------------------------- fee sets (A18)


class FeeLineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fee_group: FeeGroup
    label: Label
    fixed_amount: SignedRupiah = 0
    percent_bp: Bp = 0
    cap: Rupiah | None = None


class FeeLineRead(FeeLineIn):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: uuid.UUID
    position: int


class FeeSetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Platform
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    category_id: uuid.UUID | None = None
    seller_program: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    effective_from: date
    percent_base: PercentBase = "after_seller_voucher"
    rounding_step: Annotated[int, Field(ge=0, le=100_000)] = 0
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    lines: Annotated[list[FeeLineIn], Field(min_length=1, max_length=30)]


class FeeSetSummary(BaseModel):
    id: uuid.UUID
    platform: Platform
    name: str
    seller_program: str
    effective_from: date


class FeeSetRead(FeeSetSummary):
    category_id: uuid.UUID | None
    category_name: str | None
    percent_base: PercentBase
    rounding_step: int
    notes: str
    lines: list[FeeLineRead]
    total_rate_bp: int
    fixed_total: int
    created_at: datetime
    updated_at: datetime


class FeeSetFilters(PageParams):
    platform: Platform | None = None


# ---------------------------------------------------------------- one calculation


class PriceQuoteIn(BaseModel):
    """Forward (price → payout) or backward (required payout → price) for one fee set."""

    model_config = ConfigDict(extra="forbid")

    fee_set_id: uuid.UUID
    price: Rupiah | None = None
    target_payout: Rupiah | None = None
    seller_voucher: Rupiah = 0
    adjustment: SignedRupiah = 0
    """Biaya Penyesuaian expected after the estimate (positive = the platform takes more)."""
    hpp: Rupiah | None = None
    own_costs: Rupiah = 0

    @model_validator(mode="after")
    def _one_direction(self) -> Self:
        if (self.price is None) == (self.target_payout is None):
            raise ValueError("give either price or target_payout")
        return self


class PriceQuoteLine(BaseModel):
    fee_group: FeeGroup
    label: str
    fixed_amount: int
    percent_bp: int
    cap: int | None
    percent_amount: int
    amount: int


class PriceQuoteRead(BaseModel):
    fee_set: FeeSetSummary
    percent_base: PercentBase
    rounding_step: int
    total_rate_bp: int
    price: int
    seller_voucher: int
    base: int
    lines: list[PriceQuoteLine]
    fees_total: int
    estimated_payout: int
    """Estimasi Total Penghasilan."""
    adjustment: int
    final_payout: int
    """Penghasilan Akhir."""
    hpp: int | None
    own_costs: int
    profit: int | None
    margin_bp: int | None
    """Profit as basis points of the price."""


# ---------------------------------------------------------------- per-variant table (A18)

ProfitMode = Literal["amount", "percent"]


class PricingParams(PageParams):
    q: str | None = None
    platform: Platform | None = None
    profit_mode: ProfitMode = "percent"
    profit_value: Annotated[int, Field(ge=0, le=1_000_000_000)] = 2_000
    """Rp when `profit_mode=amount`; basis points of HPP when `percent` (2000 = 20 %)."""
    seller_voucher: Rupiah = 0
    own_costs: Rupiah = 0
    """The seller's own costs per unit, e.g. packaging."""
    adjustment: SignedRupiah = 0
    as_of: date | None = None
    """Which rates apply. Default: today in WIB."""


PricingError = Literal["NO_COST_PRICE", "NO_FEE_SET", "RATE_TOO_HIGH"]


class PlatformPrice(BaseModel):
    platform: Platform
    fee_set: FeeSetSummary | None
    recommended_price: int | None
    estimated_payout: int | None
    final_payout: int | None
    profit: int | None
    margin_bp: int | None
    listed_price: int | None
    below_recommendation: bool
    error: PricingError | None = None


class VariantPricing(BaseModel):
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    variant_name: str
    sku: str
    category_name: str | None
    shop_price: int
    hpp: int | None
    target_payout: int | None
    platforms: list[PlatformPrice]


class ListedPriceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listed_price: Rupiah | None


# ---------------------------------------------------------------- channels and stock (A19, R24)

ConnectionStatus = Literal["not_connected", "connected", "expired", "error"]
MarketplaceOrderStatus = Literal["unpaid", "paid", "shipped", "completed", "cancelled", "returned"]


class ChannelRead(BaseModel):
    platform: Platform
    label: str
    status: ConnectionStatus
    connector_available: bool
    """True when the server has this platform's app keys (or runs the fake)."""
    connect_mode: Literal["oauth", "credentials"]
    """`credentials`: Blibli asks for the seller's API key instead of a redirect."""
    connector_notes: str
    test_orders: bool
    """True only with MARKETPLACE_CHANNELS=fake outside production: the page offers test orders."""
    shop_name: str | None
    connected_at: datetime | None
    last_sync_at: datetime | None
    last_error: str | None
    mapped_skus: int
    unmapped_skus: int
    mismatched_skus: int


class ConnectStart(BaseModel):
    mode: Literal["oauth", "credentials"]
    authorize_url: str | None
    """Send the browser here (oauth). None for credentials."""


class BlibliCredentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_seller_key: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=200)
    ]
    business_partner_code: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=2, max_length=40, pattern=r"^[A-Za-z0-9-]+$"
        ),
    ]
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    """The Seller Center (MTA) login, usually an email."""
    signature_key: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    """Only if a Signature Key was set in Seller Center."""


class SyncPlatformResult(BaseModel):
    platform: Platform
    ok: bool
    orders_imported: int = 0
    orders_updated: int = 0
    units_sold: int = 0
    units_returned: int = 0
    units_short: int = 0
    stock_pushed: int = 0
    error: str | None = None


class SyncResult(BaseModel):
    platforms: list[SyncPlatformResult]


class ListingRead(BaseModel):
    id: uuid.UUID
    platform: Platform
    platform_sku: str | None
    platform_item_id: str | None
    name: str
    variant_id: uuid.UUID | None
    sku: str | None
    """Our SKU when mapped."""
    product_name: str | None
    variant_name: str | None
    listed_stock: int | None
    our_stock: int | None
    mismatch: bool
    pending_units: int
    """Units in imported orders waiting for this SKU to be mapped."""
    synced_at: datetime | None


class ListingFilters(PageParams):
    platform: Platform | None = None
    mapped: bool | None = None
    q: str | None = None


class MappingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Platform
    platform_sku: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    variant_id: uuid.UUID | None
    """None removes the mapping (stock already taken stays taken)."""


class ImportProductsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Platform


class ImportSkippedRead(BaseModel):
    platform_sku: str
    reason: str


class ImportProductsResult(BaseModel):
    """Draft products made from a platform's unmapped SKUs, each SKU mapped to its variant."""

    products: int
    variants: int
    skipped: list[ImportSkippedRead]


class PlatformStock(BaseModel):
    platform: Platform
    platform_sku: str | None
    listed_stock: int | None
    mismatch: bool


class StockRow(BaseModel):
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    variant_name: str
    sku: str
    stock: int
    reorder_point: int
    reorder_point_set: bool
    """False = the low-stock threshold is used as the minimum."""
    lead_time_days: int | None
    sold_shop: int
    sold_marketplaces: int
    avg_daily_sales: float
    """Units a day over the window, all channels. Display only; dates use whole days."""
    stock_min_date: date | None
    """When stock is expected to reach the minimum. None = no sales in the window."""
    reorder_date: date | None
    """stock_min_date minus the supplier lead time."""
    reorder_due: bool
    """The reorder date is within the reminder window (or past)."""
    platforms: list[PlatformStock]
    mismatch: bool
    oversold_units: int


class StockFilters(PageParams):
    q: str | None = None
    mismatch: bool | None = None
    reorder_due: bool | None = None


class StockRowUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reorder_point: Annotated[int, Field(ge=0, le=1_000_000)] | None = None
    lead_time_days: Annotated[int, Field(ge=0, le=365)] | None = None


class MarketplaceSettingsRead(BaseModel):
    sales_window_days: int
    reminder_days: int


class MarketplaceSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sales_window_days: Annotated[int, Field(ge=7, le=365)]
    reminder_days: Annotated[int, Field(ge=0, le=90)]


class DailySalesParams(BaseModel):
    date_from: date | None = None
    date_to: date | None = None


class DailySalesRow(BaseModel):
    day: date
    channel: Literal["shop", "tiktok_shop", "shopee", "tokopedia", "blibli", "lazada"]
    orders: int
    quantity: int
    revenue: int
    """Shop: paid order totals (sales_daily). Platforms: what buyers paid for the goods."""


class DailySales(BaseModel):
    date_from: date
    date_to: date
    rows: list[DailySalesRow]


class MarketplaceOrderItemRead(BaseModel):
    platform_sku: str
    name: str
    variant_id: uuid.UUID | None
    sku: str | None
    quantity: int
    unit_price: int
    stock_applied: int
    stock_short: int


class MarketplaceOrderRead(BaseModel):
    id: uuid.UUID
    platform: Platform
    platform_order_id: str
    status: MarketplaceOrderStatus
    ordered_at: datetime
    total: int
    items: list[MarketplaceOrderItemRead]


class MarketplaceOrderFilters(PageParams):
    platform: Platform | None = None
    status: MarketplaceOrderStatus | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


class FakeOrderIn(BaseModel):
    """Local runs only (MARKETPLACE_CHANNELS=fake): an order on a pretend platform."""

    model_config = ConfigDict(extra="forbid")

    platform: Platform
    platform_order_id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    platform_sku: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    quantity: Annotated[int, Field(ge=1, le=1000)]
    unit_price: Rupiah
    status: MarketplaceOrderStatus = "paid"


class ReorderReminder(BaseModel):
    variant_id: uuid.UUID
    product_name: str
    variant_name: str
    sku: str
    stock: int
    reorder_date: date
