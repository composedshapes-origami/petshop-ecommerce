"""Voucher schemas (R14, A7)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.vouchers import VoucherType

Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=3,
        max_length=40,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]
Rupiah = Annotated[int, Field(ge=0, le=1_000_000_000)]
VoucherStatus = Literal["active", "scheduled", "expired", "used_up", "inactive"]


class VoucherFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    type: VoucherType
    value: Rupiah = 0
    max_discount: Rupiah | None = None
    min_subtotal: Rupiah = 0
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    usage_limit: Annotated[int, Field(ge=1)] | None = None
    per_customer_limit: Annotated[int, Field(ge=1)] | None = 1
    first_order_only: bool = False
    is_active: bool = True
    show_on_shop: bool = False
    product_ids: Annotated[list[uuid.UUID], Field(max_length=500)] = Field(
        default_factory=lambda: []
    )
    category_ids: Annotated[list[uuid.UUID], Field(max_length=200)] = Field(
        default_factory=lambda: []
    )

    @model_validator(mode="after")
    def _rules(self) -> Self:
        if self.type == "percentage" and not 1 <= self.value <= 100:
            raise ValueError("percentage value must be 1-100")
        if self.type == "fixed" and self.value < 1:
            raise ValueError("fixed value must be at least Rp 1")
        if self.type in ("percentage", "free_shipping") and self.max_discount is None:
            raise ValueError("percentage and free_shipping need max_discount (R14)")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class VoucherCreate(VoucherFields):
    code: Code


class VoucherUpdate(VoucherFields):
    """Full replace of the rules (the form sends them all). A used code can't change."""

    code: Code


class VoucherRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str
    type: VoucherType
    value: int
    max_discount: int | None
    min_subtotal: int
    starts_at: datetime | None
    ends_at: datetime | None
    usage_limit: int | None
    per_customer_limit: int | None
    first_order_only: bool
    is_active: bool
    show_on_shop: bool
    used_count: int
    status: VoucherStatus
    product_ids: list[uuid.UUID]
    category_ids: list[uuid.UUID]
    created_at: datetime
    updated_at: datetime


class VoucherStats(BaseModel):
    voucher_id: uuid.UUID
    uses: int
    unique_customers: int
    total_discount: int
    revoked: int
    first_used_at: datetime | None
    last_used_at: datetime | None


class VoucherSetActive(BaseModel):
    is_active: bool
