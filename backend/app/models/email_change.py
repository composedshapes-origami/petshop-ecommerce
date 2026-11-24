"""A pending change of a customer's login email (P9).

The code goes to the NEW address and the email only switches after it's entered. Like login
codes (D21), only the HMAC is stored, never the code.
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Index, String, Uuid
from sqlmodel import Field

from app.models.base import IdMixin


class EmailChange(IdMixin, table=True):
    __tablename__ = "email_changes"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_email_changes_user_id_created_at", "user_id", "created_at"),)

    user_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    )
    new_email: str = Field(sa_type=String(320))  # pyright: ignore[reportArgumentType]
    code_hash: str = Field(sa_type=String(64))  # pyright: ignore[reportArgumentType]
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))  # pyright: ignore[reportArgumentType]
    attempts: int = 0
    consumed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
    created_at: datetime = Field(sa_type=DateTime(timezone=True))  # pyright: ignore[reportArgumentType]
