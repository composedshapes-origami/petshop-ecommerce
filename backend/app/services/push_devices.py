"""Push device subscriptions: save, list, remove (R27, D46).

One row per browser (`endpoint` is unique). A browser used for both the shop and
the admin keeps one row: each side only changes its own categories. A browser
that changes hands (another account logs in) starts over with the defaults.
"""

import hashlib
import uuid

from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.admin_sections import RBAC_SECTIONS
from app.core.config import get_settings
from app.core.errors import AppError
from app.models.auth import User
from app.models.push import PushSubscription
from app.schemas.push import (
    PushCategory,
    PushConfig,
    PushDeviceRead,
    PushStaffEvent,
    PushSubscriptionIn,
)
from app.services import push

MAX_DEVICES = 20


def config() -> PushConfig:
    s = get_settings()
    return PushConfig(
        enabled=s.push_enabled,
        public_key=s.vapid_public_key or None,
        broadcasts_enabled=s.push_enabled and s.push_broadcasts_enabled,
        customer_categories=[
            PushCategory(key=k, label=label, default=default)
            for k, (label, default) in push.CUSTOMER_CATEGORIES.items()
            if k != "promo" or s.push_broadcasts_enabled
        ],
    )


def device_key(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()[:24]


def device_read(row: PushSubscription) -> PushDeviceRead:
    return PushDeviceRead(
        id=row.id,
        device_key=device_key(row.endpoint),
        audience=row.audience,  # pyright: ignore[reportArgumentType]
        device_label=row.device_label,
        categories=list(row.categories),
        created_at=row.created_at,
        last_sent_at=row.last_sent_at,
        disabled=row.disabled_at is not None,
    )


async def list_devices(session: AsyncSession, user_id: uuid.UUID) -> list[PushDeviceRead]:
    rows = (
        await session.exec(
            select(PushSubscription)
            .where(PushSubscription.user_id == user_id)
            .order_by(col(PushSubscription.created_at).desc())
        )
    ).all()
    return [device_read(r) for r in rows]


async def staff_events(session: AsyncSession, user: User) -> list[PushStaffEvent]:
    """A23: only events for sections this person can List right now (D26)."""
    out: list[PushStaffEvent] = []
    allowed: dict[str, bool] = {}
    for key, (section, label) in push.STAFF_EVENTS.items():
        if section not in allowed:
            allowed[section] = await push._is_staff_for(session, user, section)  # pyright: ignore[reportPrivateUsage]
        if allowed[section]:
            out.append(
                PushStaffEvent(
                    key=key, label=label, section=section, section_label=RBAC_SECTIONS[section]
                )
            )
    return out


def _off() -> AppError:
    return AppError("PUSH_OFF", "Notifikasi belum diaktifkan di toko ini.", 409)


async def save(
    session: AsyncSession, user: User, scope: str, body: PushSubscriptionIn
) -> PushSubscription:
    if not get_settings().push_enabled:
        raise _off()
    if not push.is_push_service(body.endpoint):
        raise AppError(
            "PUSH_ENDPOINT_INVALID", "Browser ini tidak memakai layanan push yang dikenal.", 422
        )
    if body.audience == "staff":
        if scope != "admin":
            raise AppError("ADMIN_LOGIN_REQUIRED", "Silakan masuk di halaman admin.", 403)
        allowed = [e.key for e in await staff_events(session, user)]
        if not allowed:
            raise AppError("NOT_FOUND", "Halaman tidak ditemukan.", 404)
        side = set(push.STAFF_EVENTS)
        defaults = allowed
    else:
        allowed = [e.key for e in config().customer_categories]
        side = set(push.CUSTOMER_CATEGORIES)
        defaults = [k for k, (_, on) in push.CUSTOMER_CATEGORIES.items() if on]
    wanted = body.categories
    if wanted is not None:
        unknown = sorted(set(wanted) - set(allowed))
        if unknown:
            raise AppError(
                "PUSH_CATEGORY_INVALID",
                "Sebagian jenis notifikasi tidak tersedia untuk Anda.",
                422,
                {"categories": unknown},
            )

    row = (
        await session.exec(
            select(PushSubscription)
            .where(PushSubscription.endpoint == body.endpoint)
            .with_for_update()
        )
    ).first()
    if row is not None and row.user_id != user.id:
        await session.delete(row)  # another account's browser now: start over
        await session.flush()
        row = None
    if row is None:
        row = PushSubscription(
            user_id=user.id,
            audience=body.audience,
            endpoint=body.endpoint,
            p256dh=body.keys.p256dh,
            auth=body.keys.auth,
            categories=[],
        )
        session.add(row)
        mine: list[str] = []
    else:
        mine = [c for c in row.categories if c in side]
    if wanted is None:
        wanted = mine or defaults
    others = [c for c in row.categories if c not in side]
    row.categories = sorted(set(others) | set(wanted))
    row.audience = body.audience
    row.p256dh, row.auth = body.keys.p256dh, body.keys.auth
    row.device_label = body.device_label or row.device_label
    row.failures, row.disabled_at = 0, None
    await session.flush()
    await _cap_devices(session, user.id)
    await session.commit()
    await session.refresh(row)
    return row


async def _cap_devices(session: AsyncSession, user_id: uuid.UUID) -> None:
    ids = (
        await session.exec(
            select(PushSubscription.id)
            .where(PushSubscription.user_id == user_id)
            .order_by(col(PushSubscription.created_at).desc())
            .offset(MAX_DEVICES)
        )
    ).all()
    if ids:
        await session.exec(delete(PushSubscription).where(col(PushSubscription.id).in_(ids)))


async def remove_endpoint(session: AsyncSession, user_id: uuid.UUID, endpoint: str) -> bool:
    result = await session.exec(
        delete(PushSubscription).where(
            col(PushSubscription.user_id) == user_id, col(PushSubscription.endpoint) == endpoint
        )
    )
    await session.commit()
    return bool(result.rowcount)


async def remove_device(session: AsyncSession, user_id: uuid.UUID, device_id: uuid.UUID) -> None:
    result = await session.exec(
        delete(PushSubscription).where(
            col(PushSubscription.user_id) == user_id, col(PushSubscription.id) == device_id
        )
    )
    if not result.rowcount:
        raise AppError("NOT_FOUND", "Perangkat tidak ditemukan.", 404)
    await session.commit()
