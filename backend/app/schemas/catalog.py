"""Catalog schemas (R1-R4, A1-A3). Money is int rupiah (D16)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.text import RichText, Slug
from app.models.catalog import PetType, StockReason
from app.schemas.content import ProductImageRead

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Sku = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9._-]+$",
    ),
]
Tag = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)
]
Rupiah = Annotated[int, Field(ge=0, le=1_000_000_000)]
SeoTitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=70)]
MetaDescription = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
WarrantyMonths = Annotated[int, Field(ge=0, le=600)]
"""0 = no warranty (R25)."""


# ---------------------------------------------------------------- categories


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    slug: Slug | None = None
    parent_id: uuid.UUID | None = None
    pet_type: PetType | None = None
    position: int = 0
    description: RichText = ""
    is_active: bool = True
    seo_title: SeoTitle | None = None
    meta_description: MetaDescription | None = None


class CategoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None
    slug: Slug | None = None
    parent_id: uuid.UUID | None = None
    pet_type: PetType | None = None
    position: int | None = None
    description: RichText | None = None
    is_active: bool | None = None
    seo_title: SeoTitle | None = None
    meta_description: MetaDescription | None = None


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    parent_id: uuid.UUID | None
    pet_type: PetType | None
    position: int
    description: str
    is_active: bool
    seo_title: str | None
    meta_description: str | None
    product_count: int = 0
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------- variants


class VariantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: Sku
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] = (
        "Default"
    )
    price: Rupiah
    compare_at_price: Rupiah | None = None
    cost_price: Rupiah | None = None
    weight_grams: Annotated[int, Field(gt=0, le=100_000)]
    stock: Annotated[int, Field(ge=0, le=1_000_000)] = 0
    """Opening stock, written as a `restock` movement."""
    low_stock_threshold: Annotated[int, Field(ge=0, le=100_000)] = 5
    position: int = 0
    is_active: bool = True

    @model_validator(mode="after")
    def _compare_at(self) -> Self:
        if self.compare_at_price is not None and self.compare_at_price <= self.price:
            raise ValueError("compare_at_price must be higher than price")
        return self


class VariantUpdate(BaseModel):
    """No `stock` here: stock changes go through Inventory (D9)."""

    model_config = ConfigDict(extra="forbid")

    sku: Sku | None = None
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None
    price: Rupiah | None = None
    compare_at_price: Rupiah | None = None
    clear_compare_at_price: bool = False
    cost_price: Rupiah | None = None
    weight_grams: Annotated[int, Field(gt=0, le=100_000)] | None = None
    low_stock_threshold: Annotated[int, Field(ge=0, le=100_000)] | None = None
    position: int | None = None
    is_active: bool | None = None
    image_id: uuid.UUID | None = None
    clear_image: bool = False


class VariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    sku: str
    name: str
    price: int
    compare_at_price: int | None
    cost_price: int | None
    weight_grams: int
    stock: int
    low_stock_threshold: int
    is_low_stock: bool = False
    position: int
    is_active: bool
    image_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------- products


class ProductBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    slug: Slug | None = None
    description: RichText = ""
    short_description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    brand: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    category_id: uuid.UUID | None = None
    pet_type: PetType = "both"
    tags: Annotated[list[Tag], Field(max_length=20)] = Field(default_factory=lambda: [])
    seo_title: SeoTitle | None = None
    meta_description: MetaDescription | None = None
    is_active: bool = False
    warranty_months: WarrantyMonths = 0


class ProductCreate(ProductBase):
    variants: Annotated[list[VariantCreate], Field(min_length=1, max_length=50)]


class ProductUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    slug: Slug | None = None
    description: RichText | None = None
    short_description: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None
    ) = None
    brand: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    category_id: uuid.UUID | None = None
    clear_category: bool = False
    pet_type: PetType | None = None
    tags: Annotated[list[Tag], Field(max_length=20)] | None = None
    seo_title: SeoTitle | None = None
    meta_description: MetaDescription | None = None
    is_active: bool | None = None
    warranty_months: WarrantyMonths | None = None


class ProductRead(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: str
    short_description: str
    brand: str | None
    category_id: uuid.UUID | None
    category_name: str | None
    pet_type: PetType
    tags: list[str]
    seo_title: str | None
    meta_description: str | None
    is_active: bool
    warranty_months: int
    variants: list[VariantRead]
    images: list[ProductImageRead] = Field(default_factory=lambda: [])
    """Ordered; the first is the cover (R1)."""
    created_at: datetime
    updated_at: datetime


class ProductListItem(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    brand: str | None
    category_name: str | None
    pet_type: PetType
    is_active: bool
    variant_count: int
    min_price: int | None
    max_price: int | None
    total_stock: int
    low_stock_variants: int
    created_at: datetime


ProductSort = Literal["newest", "oldest", "name", "price_asc", "price_desc", "stock_asc"]


class BulkActive(BaseModel):
    ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=200)]
    is_active: bool


class BulkResult(BaseModel):
    updated: int


# ---------------------------------------------------------------- inventory


class InventoryItem(BaseModel):
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    variant_name: str
    sku: str
    stock: int
    low_stock_threshold: int
    is_low_stock: bool
    is_active: bool
    updated_at: datetime


class StockSet(BaseModel):
    """Quick edit: the counted stock. The difference becomes an `adjustment` movement."""

    model_config = ConfigDict(extra="forbid")

    stock: Annotated[int, Field(ge=0, le=1_000_000)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    low_stock_threshold: Annotated[int, Field(ge=0, le=100_000)] | None = None


class Restock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: Annotated[int, Field(gt=0, le=1_000_000)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    variant_id: uuid.UUID
    sku: str | None = None
    delta: int
    stock_after: int
    reason: StockReason
    note: str
    user_id: uuid.UUID | None
    user_email: str | None = None
    order_id: uuid.UUID | None
    marketplace_order_id: uuid.UUID | None = None
    created_at: datetime
