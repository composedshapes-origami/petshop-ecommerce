"""A24 push broadcasts: promos and store notices to customers who turned on "Promo & info
toko" (R27, D46). At most one per WIB day, so at most one a day per customer.

Open question 17 (are promos wanted at launch, who may send them) is unanswered, so
`PUSH_BROADCASTS_ENABLED=false` switches the whole thing off: A24 refuses, the shop
hides the "Promo" switch and nothing scheduled goes out.

Flush only; the admin request's AuditDep commits (D32). The send itself is
logged with its counts when the outbox delivers it (services/push.py).
"""

import uuid
from datetime import timedelta

from sqlalchemy import func
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.auth import User
from app.models.base import utcnow
from app.models.push import PushBroadcast, PushSubscription
from app.schemas.push import PushBroadcastIn, PushBroadcastRead
from app.services import push

MAX_AHEAD = timedelta(days=60)


def enabled() -> bool:
    s = get_settings()
    return s.push_enabled and s.push_broadcasts_enabled


def _refuse_when_off() -> None:
    if not enabled():
        raise AppError(
            "PUSH_BROADCASTS_OFF",
            "Broadcast notifikasi belum diaktifkan di toko ini.",
            409,
        )


async def audience(session: AsyncSession) -> tuple[int, int]:
    """(devices, customers) with "Promo & info toko" on."""
    row = (
        await session.exec(
            select(func.count(), func.count(func.distinct(PushSubscription.user_id)))
            .select_from(PushSubscription)
            .join(User, col(User.id) == col(PushSubscription.user_id))
            .where(
                col(PushSubscription.disabled_at).is_(None),
                col(PushSubscription.categories).contains(["promo"]),
                col(User.is_active).is_(True),
            )
        )
    ).one()
    return int(row[0]), int(row[1])


async def list_broadcasts(session: AsyncSession, limit: int = 100) -> list[PushBroadcastRead]:
    rows = (
        await session.exec(
            select(PushBroadcast, User.email)
            .join(User, col(User.id) == col(PushBroadcast.created_by), isouter=True)
            .order_by(col(PushBroadcast.scheduled_at).desc())
            .limit(limit)
        )
    ).all()
    return [to_read(b, email) for b, email in rows]


def to_read(b: PushBroadcast, email: str | None) -> PushBroadcastRead:
    return PushBroadcastRead(
        id=b.id,
        title=b.title,
        body=b.body,
        url=b.url,
        image_url=b.image_url,
        status=b.status,  # pyright: ignore[reportArgumentType]
        scheduled_at=b.scheduled_at,
        send_day=b.send_day,
        created_at=b.created_at,
        created_by_email=email,
        sent_at=b.sent_at,
        recipients=b.recipients,
        delivered=b.delivered,
        failed=b.failed,
    )


async def create(session: AsyncSession, user: User, body: PushBroadcastIn) -> PushBroadcast:
    _refuse_when_off()
    now = utcnow()
    at = body.send_at or now
    if at.tzinfo is None:
        raise AppError("VALIDATION_ERROR", "Waktu kirim harus menyertakan zona waktu.", 422)
    if at < now - timedelta(minutes=1):
        raise AppError("BROADCAST_IN_PAST", "Waktu kirim sudah lewat.", 422)
    if at > now + MAX_AHEAD:
        raise AppError("BROADCAST_TOO_FAR", "Jadwal paling lama 60 hari ke depan.", 422)
    day = push.wib_day(at)
    taken = (
        await session.exec(
            select(PushBroadcast.id).where(
                PushBroadcast.send_day == day, PushBroadcast.status != "cancelled"
            )
        )
    ).first()
    if taken is not None:
        raise AppError(
            "BROADCAST_DAILY_LIMIT",
            "Sudah ada broadcast untuk tanggal itu. Maksimal satu broadcast per hari.",
            409,
            {"send_day": day},
        )
    b = PushBroadcast(
        title=body.title,
        body=body.body,
        url=body.url,
        image_url=body.image_url,
        scheduled_at=max(at, now),
        send_day=day,
        created_by=user.id,
    )
    session.add(b)
    await session.flush()
    if at <= now:
        await push.send_broadcast(session, b)
    return b


async def get(session: AsyncSession, broadcast_id: uuid.UUID) -> PushBroadcast:
    b = await session.get(PushBroadcast, broadcast_id)
    if b is None:
        raise AppError("NOT_FOUND", "Broadcast tidak ditemukan.", 404)
    return b


async def cancel(session: AsyncSession, b: PushBroadcast) -> PushBroadcast:
    if b.status != "scheduled":
        raise AppError("INVALID_TRANSITION", "Hanya broadcast terjadwal yang bisa dibatalkan.", 409)
    b.status = "cancelled"
    await session.flush()
    return b
