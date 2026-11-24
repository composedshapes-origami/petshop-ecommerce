"""Data retention setting (R25, A20, D40). A single row, id = 1."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

DEFAULT_RETENTION_YEARS = 10
"""Indonesian bookkeeping rules are commonly cited as 10 years; to confirm (open question 13)."""


class DataRetention(SQLModel, table=True):
    __tablename__ = "data_retention"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_data_retention_singleton"),
        CheckConstraint("years >= 1 AND years <= 50", name="ck_data_retention_years"),
    )

    id: int = Field(default=1, primary_key=True)
    years: int = DEFAULT_RETENTION_YEARS
    """Keep orders, payments, marketplace orders, stock movements and sales events this long."""
    updated_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    updated_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))  # pyright: ignore[reportArgumentType]
    last_run_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))  # pyright: ignore[reportArgumentType]
    last_run_result: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSONB, nullable=True)
    )
