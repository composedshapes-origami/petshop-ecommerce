"""Server wishlist for logged-in customers (P16, R7). Guests keep theirs in the browser."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Index, Uuid
from sqlmodel import Field, SQLModel

from app.models.base import utcnow


class WishlistItem(SQLModel, table=True):
    __tablename__ = "wishlist_items"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_wishlist_items_user_id_created_at", "user_id", "created_at"),)

    user_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    )
    product_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
