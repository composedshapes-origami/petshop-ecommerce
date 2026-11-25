"""Media, product images and content (D18, R1, A1, A11)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, TimestampMixin

MediaPurpose = Literal["product", "banner", "blog", "page", "brand", "hero"]
BannerPlacement = Literal["hero", "promo"]
PostStatus = Literal["draft", "published"]


def _tz() -> DateTime:
    return DateTime(timezone=True)


class Media(IdMixin, TimestampMixin, table=True):
    """One uploaded image, re-encoded to WebP at several widths. Only keys are stored."""

    __tablename__ = "media"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_media_purpose_created_at", "purpose", "created_at"),)

    purpose: str = Field(max_length=16)
    width: int
    height: int
    sizes: list[dict[str, Any]] = Field(sa_column=Column(JSONB, nullable=False))
    """[{"w": 400, "key": "media/<id>/400.webp", "bytes": 12345}, …] smallest first."""
    original_format: str = Field(max_length=10)
    sha256: str = Field(max_length=64, index=True)
    alt: str = Field(default="", max_length=200)
    created_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )


class ProductImage(SQLModel, table=True):
    """Up to 8 per product, ordered; position 0 is the cover (R1)."""

    __tablename__ = "product_images"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_product_images_product_id_position", "product_id", "position"),)

    product_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    )
    media_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("media.id", ondelete="RESTRICT"), primary_key=True)
    )
    position: int = 0
    alt: str = Field(default="", max_length=200)


class Banner(IdMixin, TimestampMixin, table=True):
    __tablename__ = "banners"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_banners_placement_position", "placement", "position"),
        CheckConstraint("placement IN ('hero', 'promo')", name="ck_banners_placement"),
        CheckConstraint(
            "ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at", name="ck_banners_window"
        ),
    )

    title: str = Field(max_length=120)
    subtitle: str = Field(default="", max_length=240)
    cta_label: str = Field(default="", max_length=40)
    link_url: str | None = Field(default=None, max_length=300)
    image_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("media.id", ondelete="RESTRICT"), nullable=False)
    )
    mobile_image_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("media.id", ondelete="RESTRICT"))
    )
    placement: str = Field(default="hero", max_length=10)
    position: int = 0
    starts_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    ends_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    is_active: bool = True


class BlogPost(IdMixin, TimestampMixin, table=True):
    __tablename__ = "blog_posts"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_blog_posts_status_published_at", "status", "published_at"),
        Index("ix_blog_posts_tags", "tags", postgresql_using="gin"),
        CheckConstraint("status IN ('draft', 'published')", name="ck_blog_posts_status"),
    )

    title: str = Field(max_length=160)
    slug: str = Field(sa_column=Column(String(120), unique=True, nullable=False))
    excerpt: str = Field(default="", max_length=300)
    body: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    """Sanitised HTML (D30)."""
    cover_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("media.id", ondelete="RESTRICT"))
    )
    category: str | None = Field(default=None, max_length=60)
    tags: list[str] = Field(
        default_factory=lambda: [],
        sa_column=Column(ARRAY(String(40)), nullable=False, server_default="{}"),
    )
    seo_title: str | None = Field(default=None, max_length=70)
    meta_description: str | None = Field(default=None, max_length=160)
    status: str = Field(default="draft", max_length=10)
    published_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    author_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    deleted_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class Faq(IdMixin, TimestampMixin, table=True):
    __tablename__ = "faqs"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_faqs_group_position", "group", "position"),)

    question: str = Field(max_length=240)
    answer: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    group: str = Field(default="Umum", max_length=60)
    position: int = 0
    is_active: bool = True


class Page(IdMixin, TimestampMixin, table=True):
    """Static pages: About, Shipping & Return, Terms, Privacy, … (A11)."""

    __tablename__ = "pages"  # pyright: ignore[reportAssignmentType]

    slug: str = Field(sa_column=Column(String(120), unique=True, nullable=False))
    title: str = Field(max_length=160)
    body: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    seo_title: str | None = Field(default=None, max_length=70)
    meta_description: str | None = Field(default=None, max_length=160)
    is_published: bool = False


class StoreSettings(SQLModel, table=True):
    """A single row (id = 1), validated by schemas.content.StoreSettingsData."""

    __tablename__ = "store_settings"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (CheckConstraint("id = 1", name="ck_store_settings_singleton"),)

    id: int = Field(default=1, primary_key=True)
    data: dict[str, Any] = Field(
        default_factory=lambda: {}, sa_column=Column(JSONB, nullable=False)
    )
    updated_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    updated_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
