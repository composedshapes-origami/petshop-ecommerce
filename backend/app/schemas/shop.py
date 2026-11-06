"""Public catalog schemas for the storefront (P2-P5, P19, R5, R22).

No cost price, no inactive variants, no admin fields (D29).
"""

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.models.catalog import PetType
from app.schemas.content import ProductImageRead

ShopSort = Literal["newest", "price_asc", "price_desc", "best_selling"]


class ShopFilters(BaseModel):
    """Query parameters of `GET /catalog/products` (all optional, all in the URL, R5)."""

    q: Annotated[str, Field(max_length=100)] | None = None
    category: Annotated[str, Field(max_length=120)] | None = None
    """Category slug. A parent includes its children."""
    pet_type: Literal["dog", "cat"] | None = None
    """`dog` also returns products for `both`."""
    brand: Annotated[str, Field(max_length=80)] | None = None
    min_price: Annotated[int, Field(ge=0, le=1_000_000_000)] | None = None
    max_price: Annotated[int, Field(ge=0, le=1_000_000_000)] | None = None
    in_stock: bool = False
    on_sale: bool = False
    sort: ShopSort = "newest"


class ShopVariant(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    price: int
    compare_at_price: int | None
    discount_percent: int | None
    """Whole percent off compare-at, for the "-20%" badge (R2)."""
    weight_grams: int
    stock: int
    in_stock: bool
    image: ProductImageRead | None = None


class ShopProductCard(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    brand: str | None
    category_name: str | None
    pet_type: PetType
    short_description: str
    cover: ProductImageRead | None
    min_price: int
    max_price: int
    compare_at_price: int | None
    """Compare-at of the cheapest on-sale variant, when any variant is on sale."""
    discount_percent: int | None
    on_sale: bool
    in_stock: bool


class ShopProduct(ShopProductCard):
    description: str
    """Sanitised HTML (D30)."""
    tags: list[str]
    category_slug: str | None
    seo_title: str | None
    meta_description: str | None
    variants: list[ShopVariant]
    images: list[ProductImageRead]


class ShopCategory(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    parent_id: uuid.UUID | None
    pet_type: PetType | None
    description: str
    seo_title: str | None
    meta_description: str | None
    product_count: int


class ShopFacets(BaseModel):
    """What the filter sidebar offers, for the current pet type."""

    categories: list[ShopCategory]
    brands: list[str]
    min_price: int | None
    max_price: int | None
