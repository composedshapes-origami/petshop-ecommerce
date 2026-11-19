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
