import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, func
from sqlmodel import Field, SQLModel

from app.core.ids import new_id


def utcnow() -> datetime:
    return datetime.now(UTC)


class IdMixin(SQLModel):
    """UUIDv7 primary key (D6). Mix into every `table=True` model."""

    id: uuid.UUID = Field(default_factory=new_id, primary_key=True)


class TimestampMixin(SQLModel):
    """`created_at` / `updated_at` as timestamptz, always UTC (N7)."""

    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": func.now()},
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": func.now(), "onupdate": utcnow},
    )
