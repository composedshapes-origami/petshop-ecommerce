"""Media and content schemas (D18, A1 images, A11)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.text import RichText, Slug
from app.models.content import BannerPlacement, MediaPurpose, PostStatus
from app.schemas.common import SafeUrl

Alt = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
SeoTitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=70)]
MetaDescription = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Tag = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)
]


class MediaRead(BaseModel):
    id: uuid.UUID
    purpose: MediaPurpose
    width: int
    height: int
    alt: str
    urls: dict[str, str]
    """{"400": url, "800": url, "1600": url}: build srcset from these (N1)."""
    src: str
    created_at: datetime


class MediaAlt(BaseModel):
    alt: Alt


class ProductImageIn(BaseModel):
    media_id: uuid.UUID
    alt: Alt = ""


class ProductImagesUpdate(BaseModel):
    """The full ordered list; the first is the cover (R1). Drag-to-reorder sends it again."""

    images: Annotated[list[ProductImageIn], Field(max_length=8)]


class ProductImageRead(BaseModel):
    media_id: uuid.UUID
    position: int
    alt: str
    urls: dict[str, str]
    src: str


# ---------------------------------------------------------------- banners


class BannerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    subtitle: Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)] = ""
    cta_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] = ""
    link_url: SafeUrl | None = None
    image_id: uuid.UUID
    mobile_image_id: uuid.UUID | None = None
    placement: BannerPlacement = "hero"
    position: int = 0
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _window(self) -> Self:
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class BannerRead(BaseModel):
    id: uuid.UUID
    title: str
    subtitle: str
    cta_label: str
    link_url: str | None
    image: MediaRead
    mobile_image: MediaRead | None
    placement: BannerPlacement
    position: int
    starts_at: datetime | None
    ends_at: datetime | None
    is_active: bool
    is_live: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------- blog


class BlogPostIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    slug: Slug | None = None
    excerpt: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    body: RichText = ""
    cover_id: uuid.UUID | None = None
    category: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    tags: Annotated[list[Tag], Field(max_length=20)] = Field(default_factory=lambda: [])
    seo_title: SeoTitle | None = None
    meta_description: MetaDescription | None = None
    status: PostStatus = "draft"
    published_at: datetime | None = None
    """Leave empty to use the moment it's first published; a future time schedules it."""


class BlogPostRead(BaseModel):
    id: uuid.UUID
    title: str
    slug: str
    excerpt: str
    body: str
    cover: MediaRead | None
    category: str | None
    tags: list[str]
    seo_title: str | None
    meta_description: str | None
    status: PostStatus
    published_at: datetime | None
    is_live: bool
    author_email: str | None
    created_at: datetime
    updated_at: datetime


class BlogCount(BaseModel):
    name: str
    count: int


class BlogFacets(BaseModel):
    categories: list[BlogCount]
    tags: list[BlogCount]


# ---------------------------------------------------------------- FAQ, pages


class FaqIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=240)]
    answer: RichText
    group: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] = (
        "Umum"
    )
    position: int = 0
    is_active: bool = True


class FaqRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question: str
    answer: str
    group: str
    position: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: Slug
    title: Title
    body: RichText = ""
    seo_title: SeoTitle | None = None
    meta_description: MetaDescription | None = None
    is_published: bool = False


class PageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    body: str
    seo_title: str | None
    meta_description: str | None
    is_published: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------- store settings


class OriginAddress(BaseModel):
    """Where parcels ship from (R16). `district_id` is KiriminAja's area id (D10)."""

    model_config = ConfigDict(extra="forbid")

    province: str = ""
    city: str = ""
    district: str = ""
    district_id: str = ""
    postal_code: Annotated[str, StringConstraints(pattern=r"^(\d{5})?$")] = ""
    street: Annotated[str, StringConstraints(max_length=300)] = ""


class SocialLinks(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instagram: SafeUrl | None = None
    tiktok: SafeUrl | None = None
    facebook: SafeUrl | None = None
    youtube: SafeUrl | None = None
    shopee: SafeUrl | None = None
    tokopedia: SafeUrl | None = None


DEFAULT_HERO_ALT = "Anjing dan kucing peliharaan yang sehat dan bahagia"


class StoreSettingsData(BaseModel):
    """A11 store settings. The store name and look live in Store branding (A17, D31)."""

    model_config = ConfigDict(extra="forbid")

    contact_email: Annotated[str, StringConstraints(max_length=200)] = ""
    phone: Annotated[str, StringConstraints(pattern=r"^(\+62\d{8,13})?$")] = ""
    whatsapp: Annotated[str, StringConstraints(pattern=r"^(62\d{8,13})?$")] = ""
    """International format without +, for wa.me links (R19)."""
    whatsapp_message: Annotated[str, StringConstraints(max_length=300)] = (
        "Halo, saya mau tanya tentang pesanan saya."
    )
    business_hours: Annotated[str, StringConstraints(max_length=120)] = ""
    origin: OriginAddress = Field(default_factory=OriginAddress)
    social: SocialLinks = Field(default_factory=SocialLinks)
    ga4_measurement_id: Annotated[str, StringConstraints(pattern=r"^(G-[A-Z0-9]{4,20})?$")] = ""
    meta_pixel_id: Annotated[str, StringConstraints(pattern=r"^(\d{10,20})?$")] = ""
    google_site_verification: Annotated[
        str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{0,100}$")
    ] = ""
    cargo_min_weight_grams: Annotated[int, Field(ge=0, le=1_000_000)] = 10_000
    """R16: show the cargo tier from this cart weight."""
    home_hero_image: uuid.UUID | None = None
    """The Beranda hero photo: a `media` row with purpose `hero`. None keeps the plain hero."""
    home_hero_alt: Alt = DEFAULT_HERO_ALT
    """Alt text for the hero photo; blank falls back to the default."""


class StoreSettingsRead(BaseModel):
    data: StoreSettingsData
    home_hero_image: MediaRead | None = None
    """`data.home_hero_image` with its URLs and size, for the admin thumbnail."""
    updated_at: datetime | None
    updated_by_email: str | None


class HomeContent(BaseModel):
    """What the Beranda (homepage) needs from A11 besides banners, products and posts."""

    hero_image: MediaRead | None
    hero_alt: str


class PublicStoreSettings(BaseModel):
    """What the storefront may see (no internal ids)."""

    contact_email: str
    phone: str
    whatsapp: str
    whatsapp_message: str
    business_hours: str
    city: str
    address: str
    """District, city and province on one line, for the contact page map (P12). No street."""
    social: SocialLinks
    ga4_measurement_id: str
    meta_pixel_id: str
    google_site_verification: str


# ---------------------------------------------------------------- payment check


class SnapFailureRead(BaseModel):
    at: datetime
    http_status: int | None
    messages: list[str]


class PaymentCheckRead(BaseModel):
    """A11 diagnostics for Midtrans. Says what kind of keys are set, never the keys."""

    provider: str
    sandbox: bool | None
    server_key: Literal["sandbox", "standard", "unknown", "missing"]
    client_key: Literal["sandbox", "standard", "unknown", "missing"]
    auth_ok: bool | None
    message: str
    hints: list[str]
    last_snap_error: SnapFailureRead | None


class SitemapEntry(BaseModel):
    """One public URL for /sitemap.xml (M1), as a path on the shop's origin."""

    path: str
    lastmod: datetime | None
