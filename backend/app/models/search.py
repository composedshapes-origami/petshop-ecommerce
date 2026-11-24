"""Storefront search log for the "Kata kunci populer" report (R26, A22, D42).

One row per submitted search: the normalised term, how many products matched,
and when. Nothing about who searched (no user, IP, session or device).
"""

from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlmodel import Field

from app.models.base import IdMixin, utcnow


class SearchEvent(IdMixin, table=True):
    __tablename__ = "search_events"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_search_events_created_at", "created_at"),
        Index("ix_search_events_term_created_at", "term", "created_at"),
    )

    term: str = Field(sa_type=String(100))  # pyright: ignore[reportArgumentType]
    result_count: int
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
