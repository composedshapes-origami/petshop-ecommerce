"""Web Push (R27, D46): device subscriptions, the send outbox, broadcasts, alert marks.

- `push_subscriptions`: one row per browser (endpoint unique) with the categories
  that device turned on. 404/410 from the push service deletes it; 3 other
  failures in a row disable it.
- `push_outbox`: a notification to send, written in the same transaction as the
  change it reports, so nothing goes out for a change that rolled back. It is
  sent after the commit (D46) and never retried.
- `push_broadcasts`: A24 promos and store notices, with their counts.
- `push_alert_marks`: "already told staff about this" keys (one reminder per
  order, one reorder alert per variant and date, …).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, utcnow


def _tz() -> DateTime:
    return DateTime(timezone=True)


class PushSubscription(IdMixin, table=True):
    __tablename__ = "push_subscriptions"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("audience IN ('customer', 'staff')", name="ck_push_subscriptions_audience"),
        Index("ix_push_subscriptions_categories", "categories", postgresql_using="gin"),
    )

    user_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    audience: str = Field(max_length=8)
    """Where it was turned on: the shop (`customer`) or the admin (`staff`)."""
    endpoint: str = Field(sa_column=Column(Text, unique=True, nullable=False))
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)
    device_label: str = Field(default="", max_length=80)
    categories: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False))
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    last_sent_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    failures: int = 0
    disabled_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class PushBroadcast(IdMixin, table=True):
    """A24. `scheduled` → `sent` (or `cancelled`). One per WIB day."""

    __tablename__ = "push_broadcasts"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled', 'sending', 'sent', 'cancelled')",
            name="ck_push_broadcasts_status",
        ),
        Index("ix_push_broadcasts_status_scheduled_at", "status", "scheduled_at"),
        Index(
            "uq_push_broadcasts_send_day",
            "send_day",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
    )

    title: str = Field(max_length=60)
    body: str = Field(max_length=160)
    url: str = Field(max_length=300)
    image_url: str | None = Field(default=None, max_length=500)
    status: str = Field(default="scheduled", max_length=10)
    scheduled_at: datetime = Field(sa_type=_tz())  # pyright: ignore[reportArgumentType]
    send_day: str = Field(sa_column=Column(String(10), nullable=False))
    """WIB date (`YYYY-MM-DD`) it goes out on. Unique unless cancelled: one a day (R27)."""
    created_by: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    )
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    sent_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    recipients: int = 0
    """Devices it was sent to."""
    delivered: int = 0
    """Accepted by the browser's push service."""
    failed: int = 0


class PushOutbox(IdMixin, table=True):
    __tablename__ = "push_outbox"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint(
            "target IN ('users', 'staff', 'broadcast', 'test')", name="ck_push_outbox_target"
        ),
        Index("ix_push_outbox_pending", "created_at", postgresql_where="sent_at IS NULL"),
    )

    target: str = Field(max_length=10)
    event: str = Field(max_length=32)
    user_ids: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False))
    """`users` and `test`: who gets it. Empty for `staff` and `broadcast`."""
    section: str | None = Field(default=None, max_length=20)
    """`staff`: the admin section whose `list` the person needs (D26)."""
    endpoint: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    """`test`: only this device."""
    payload: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    ttl: int = 86400
    urgency: str = Field(default="normal", max_length=8)
    broadcast_id: uuid.UUID | None = Field(
        default=None, sa_column=Column(Uuid, ForeignKey("push_broadcasts.id", ondelete="SET NULL"))
    )
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    sent_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    result: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB, nullable=True))


class PushAlertMark(SQLModel, table=True):
    __tablename__ = "push_alert_marks"  # pyright: ignore[reportAssignmentType]

    key: str = Field(sa_column=Column(String(120), primary_key=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=_tz())  # pyright: ignore[reportArgumentType]
