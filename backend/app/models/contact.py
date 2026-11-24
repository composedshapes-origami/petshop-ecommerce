"""Messages from the storefront contact form (P12).

Kept so a lost email isn't a lost customer, and so the form can be rate limited
per IP and per sender.
"""

from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlmodel import Field

from app.models.base import IdMixin, utcnow


class ContactMessage(IdMixin, table=True):
    __tablename__ = "contact_messages"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_contact_messages_ip_created_at", "ip", "created_at"),
        Index("ix_contact_messages_email_created_at", "email", "created_at"),
    )

    name: str = Field(sa_type=String(100))  # pyright: ignore[reportArgumentType]
    email: str = Field(sa_type=String(200))  # pyright: ignore[reportArgumentType]
    phone: str = Field(default="", sa_type=String(20))  # pyright: ignore[reportArgumentType]
    message: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    ip: str | None = Field(default=None, sa_type=String(45))  # pyright: ignore[reportArgumentType]
    emailed: bool = False
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
