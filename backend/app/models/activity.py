"""Admin activity log (A16, D27). A TimescaleDB hypertable in real databases."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Index, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.core.ids import new_id
from app.models.base import utcnow


class AdminActivity(SQLModel, table=True):
    """Append-only. No update/delete API exists, nobody edits it (D27)."""

    __tablename__ = "admin_activity_log"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_admin_activity_log_created_at", "created_at"),
        Index("ix_admin_activity_log_user_id_created_at", "user_id", "created_at"),
        Index("ix_admin_activity_log_menu_key_created_at", "menu_key", "created_at"),
        Index("ix_admin_activity_log_entity_entity_id", "entity", "entity_id"),
    )

    # Hypertables need the time column in every unique index, so the PK is (id, created_at).
    id: uuid.UUID = Field(default_factory=new_id, sa_column=Column(Uuid, primary_key=True))
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), primary_key=True, nullable=False),
    )
    user_id: uuid.UUID | None = Field(default=None, sa_column=Column(Uuid, nullable=True))
    """No FK: the log must outlive the user row."""
    user_email: str | None = Field(default=None, max_length=320)
    role_names: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False))
    ip: str | None = Field(default=None, max_length=64)
    user_agent: str | None = Field(default=None, max_length=300)
    request_id: str | None = Field(default=None, max_length=64)
    menu_key: str | None = Field(default=None, max_length=40)
    action: str = Field(max_length=32)
    """One of the 6 permissions, or login / logout / login_failed / denied …"""
    granted: bool = True
    entity: str | None = Field(default=None, max_length=40)
    entity_id: str | None = Field(default=None, max_length=64)
    method: str | None = Field(default=None, max_length=8)
    path: str | None = Field(default=None, max_length=300)
    status_code: int | None = None
    before: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    after: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    details: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
