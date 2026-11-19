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
