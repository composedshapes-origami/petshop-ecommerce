"""Store branding versions (A17, D31)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, String, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.models.base import IdMixin, TimestampMixin

BrandStatus = Literal["draft", "published", "archived"]


class BrandVersion(IdMixin, TimestampMixin, table=True):
    """One saved brand. One `published` row, at most one `draft` (partial unique indexes)."""

    __tablename__ = "brand_versions"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'published', 'archived')", name="ck_brand_versions_status"
        ),
        Index(
            "ux_brand_versions_one_published",
            "status",
            unique=True,
            postgresql_where=text("status = 'published'"),
        ),
        Index(
            "ux_brand_versions_one_draft",
            "status",
            unique=True,
            postgresql_where=text("status = 'draft'"),
        ),
        Index("ix_brand_versions_status_published_at", "status", "published_at"),
    )

    status: str = Field(sa_column=Column(String(16), nullable=False))
    data: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    """Validated by app.schemas.brand.BrandData on every write."""
    created_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    published_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    published_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
