"""Reports, best sellers, dashboard (A8, A9, A12). Dates are WIB calendar days (N7)."""

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.marketplace import ReorderReminder

Granularity = Literal["day", "week", "month"]
BestBy = Literal["quantity", "revenue"]
BestLevel = Literal["product", "variant"]


class SalesPoint(BaseModel):
    period: dt.date
    """First WIB day of the bucket."""
    orders: int
    items: int
    revenue: int
    """Order totals incl. shipping, net of refunds."""
    product_revenue: int
    """Line totals minus voucher discounts, net of refunds."""
    discount: int
    average_order_value: int


class SalesReport(BaseModel):
    date_from: dt.date
    date_to: dt.date
    granularity: Granularity
    points: list[SalesPoint]
    totals: SalesPoint


class BestSeller(BaseModel):
    rank: int
    product_id: uuid.UUID
    product_name: str
    variant_id: uuid.UUID | None
    variant_name: str | None
    sku: str | None
    quantity: int
    revenue: int


class BestSellersReport(BaseModel):
    date_from: dt.date
    date_to: dt.date
    by: BestBy
    level: BestLevel
    items: list[BestSeller]


class Dashboard(BaseModel):
    today_revenue: int
    today_orders: int
    month_revenue: int
    month_orders: int
    awaiting_processing: int
    """Paid orders nobody has started packing (status `paid`)."""
    pending_payment: int
    low_stock_variants: int
    last_30_days: list[SalesPoint]
    reorder_due: int = 0
    """Variants whose reorder date (R24) is within the reminder window or past."""
    reorder_reminders: list[ReorderReminder] = Field(default_factory=lambda: [])
    """The soonest few of them."""


class AttributionRow(BaseModel):
    """Paid orders from one source / medium / campaign (A21, R26)."""

    source: str
    """`utm_source`, else the click ID's network (gclid → google), else `(direct)`."""
    medium: str
    """`utm_medium`, else `cpc` / `paid_social` from the click ID, else `(none)`."""
    campaign: str | None
    orders: int
    revenue: int
    """Order totals incl. shipping. Refunded orders are left out."""
    average_order_value: int
    share: float
    """This row's part of the range's revenue, 0-1."""


class AttributionTotals(BaseModel):
    orders: int
    revenue: int
    attributed_orders: int
    """Orders that came with UTM tags or a click ID (not direct)."""


class AttributionReport(BaseModel):
    date_from: dt.date
    date_to: dt.date
    rows: list[AttributionRow]
    totals: AttributionTotals


class SearchTermRow(BaseModel):
    """One normalised search term in the range (A22)."""

    term: str
    searches: int
    last_result_count: int
    """Products found the last time it was searched."""


class SearchTermsReport(BaseModel):
    date_from: dt.date
    date_to: dt.date
    total_searches: int
    zero_result_searches: int
    top: list[SearchTermRow]
    """Most searched first."""
    zero_results: list[SearchTermRow]
    """Searched terms whose last search found nothing: products to add or tags to fix."""
