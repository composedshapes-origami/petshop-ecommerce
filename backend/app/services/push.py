"""Web Push: the only place notifications are queued and sent (R27, D46).

Queueing: `notify_users()`, `notify_staff()`, `queue_broadcast()` and `queue_test()`
add a `push_outbox` row to the caller's session. It's committed with the change
it reports, so a rolled-back change sends nothing. Nothing is queued while push
is off (no VAPID keys).

Sending, always after the commit:
- `PUSH_DELIVERY=background` (Render, no worker): a commit that queued something
  starts `deliver_pending()` as a background task in the same process.
- `PUSH_DELIVERY=worker` (compose): the worker polls the outbox every 10 s.
Each row is claimed with `FOR UPDATE SKIP LOCKED`, marked sent, then sent once:
a send is never retried beyond what the push service does itself.

Who gets what is decided when the row is sent, not when it was queued:
customers get their own order updates (category `orders`) and promos
(`promo`, off by default); staff get an event only if they are still active
and still have `list` on its section (D26), so a suspension or role change
stops it on the next event.

Payloads are `{title, body, url, tag, icon}` in Bahasa Indonesia and never carry
a customer's name, email, phone or address (R27).
"""

import asyncio
import json
import logging
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, Final, Literal, Protocol
from urllib.parse import urlsplit

import anyio
import sqlalchemy as sa
from sqlalchemy import event as sa_event
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.orm import Session
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings, get_settings
from app.models.activity import AdminActivity
from app.models.auth import SUPERADMIN_ROLE, User
from app.models.base import utcnow
from app.models.push import PushBroadcast, PushOutbox, PushSubscription

log = logging.getLogger(__name__)

WIB: Final = timezone(timedelta(hours=7))
DAY: Final = 24 * 3600
REMINDER_TTL: Final = 30 * 60
MAX_FAILURES: Final = 3
REMINDER_BEFORE: Final = timedelta(minutes=30)
UNPROCESSED_LOOKBACK: Final = timedelta(hours=48)
"""Paid orders older than this past the cutoff are old news, not a "belum diproses" alert."""
INSTANT_METHODS: Final = frozenset({"qris", "gopay", "shopeepay"})
"""Their window is 15 minutes (R15), too short for a 30-minute reminder."""

# Customer categories: key → (label, on by default). R27.
CUSTOMER_CATEGORIES: Final[dict[str, tuple[str, bool]]] = {
    "orders": ("Update pesanan", True),
    "promo": ("Promo & info toko", False),
}
# Staff events: key → (section whose `list` is needed, label). R27, A23.
STAFF_EVENTS: Final[dict[str, tuple[str, str]]] = {
    "new_order": ("orders", "Pesanan baru dibayar"),
    "order_unprocessed": ("orders", "Pesanan dibayar belum diproses"),
    "low_stock": ("inventory", "Stok varian menipis"),
    "reorder_due": ("marketplace", "Tanggal pesan ulang tiba"),
    "marketplace_sync": ("marketplace", "Sinkronisasi marketplace gagal atau koneksi hampir habis"),
    "contact_message": ("content", "Pesan baru dari formulir kontak"),
    "bad_signature": ("payments", "Notifikasi Midtrans dengan tanda tangan salah"),
}
ALL_CATEGORIES: Final = frozenset(CUSTOMER_CATEGORIES) | frozenset(STAFF_EVENTS)

# Browsers' push services. The backend POSTs to the endpoint a browser gave us, so
# anything else is refused: no requests to internal hosts on a client's say-so.
PUSH_SERVICE_HOSTS: Final = (
    "fcm.googleapis.com",  # Chrome, Edge on Android, Opera, Samsung
    ".push.services.mozilla.com",  # Firefox
    ".notify.windows.com",  # Edge on Windows
    ".push.apple.com",  # Safari, iOS Home Screen apps
)

Urgency = Literal["very-low", "low", "normal", "high"]


def is_push_service(endpoint: str) -> bool:
    parts = urlsplit(endpoint)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host or parts.username or parts.port not in (None, 443):
        return False
    return any(host == h or (h.startswith(".") and host.endswith(h)) for h in PUSH_SERVICE_HOSTS)


def rupiah(amount: int) -> str:
    """125000 → "Rp125.000" (D16 style, the same as formatRupiah)."""
    return "Rp" + f"{amount:,}".replace(",", ".")


@dataclass(frozen=True)
class Payload:
    title: str
    body: str
    url: str
    tag: str
    image: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "title": self.title[:60],
            "body": self.body[:160],
            "url": self.url,
            "tag": self.tag[:64],
        }
        if self.image:
            out["image"] = self.image
        return out


# ---------------------------------------------------------------- queueing

_KICK: Final = "push_kick"


def _queue(session: AsyncSession, row: PushOutbox) -> PushOutbox | None:
    if not get_settings().push_enabled:
        return None
    session.add(row)
    session.info[_KICK] = True
    return row


def notify_users(
    session: AsyncSession,
    user_ids: Iterable[uuid.UUID],
    event: str,
    payload: Payload,
    *,
    ttl: int = DAY,
    urgency: Urgency = "normal",
) -> PushOutbox | None:
    """A customer's own order update (category `orders`)."""
    return _queue(
        session,
        PushOutbox(
            target="users",
            event=event,
            user_ids=[str(u) for u in user_ids],
            payload=payload.to_dict(),
            ttl=ttl,
            urgency=urgency,
        ),
    )


def notify_staff(
    session: AsyncSession, event: str, payload: Payload, *, urgency: Urgency = "normal"
) -> PushOutbox | None:
    section, _ = STAFF_EVENTS[event]
    return _queue(
        session,
        PushOutbox(
            target="staff",
            event=event,
            section=section,
            payload=payload.to_dict(),
            ttl=DAY,
            urgency=urgency,
        ),
    )


def queue_test(
    session: AsyncSession, user_id: uuid.UUID, endpoint: str | None, *, staff: bool
) -> PushOutbox | None:
    payload = Payload(
        title="Tes notifikasi",
        body="Notifikasi di perangkat ini sudah aktif.",
        url="/admin/notifikasi" if staff else "/akun",
        tag="test",
    )
    return _queue(
        session,
        PushOutbox(
            target="test",
            event="test",
            user_ids=[str(user_id)],
            endpoint=endpoint,
            payload=payload.to_dict(),
            ttl=600,
        ),
    )


def queue_broadcast(session: AsyncSession, broadcast: PushBroadcast) -> PushOutbox | None:
    payload = Payload(
        title=broadcast.title,
        body=broadcast.body,
        url=broadcast.url,
        tag=f"promo-{broadcast.send_day}",
        image=broadcast.image_url,
    )
    return _queue(
        session,
        PushOutbox(
            target="broadcast",
            event="promo",
            payload=payload.to_dict(),
            ttl=DAY,
            broadcast_id=broadcast.id,
        ),
    )


async def alert_once(session: AsyncSession, key: str) -> bool:
    """True the first time `key` is seen (in this transaction's view); then False."""
    stmt = sa.text(
        "INSERT INTO push_alert_marks (key, created_at) VALUES (:key, :at) "
        "ON CONFLICT (key) DO NOTHING RETURNING key"
    ).bindparams(key=key[:120], at=utcnow())
    conn = await session.connection()
    return (await conn.execute(stmt)).first() is not None


# ---------------------------------------------------------------- hook helpers

_ORDER_UPDATES: Final[dict[str, tuple[str, str]]] = {
    "paid": ("Pembayaran diterima", "Pesanan {n} sudah dibayar. Kami siapkan segera."),
    "shipped": ("Pesanan dikirim", "Pesanan {n} dikirim{via}."),
    "delivered": ("Pesanan sampai", "Pesanan {n} sudah sampai. Terima kasih sudah belanja!"),
    "expired": (
        "Pesanan kedaluwarsa",
        "Waktu bayar pesanan {n} habis, jadi pesanan dibatalkan. Silakan pesan lagi.",
    ),
}


def order_status_changed(
    session: AsyncSession,
    *,
    order_id: uuid.UUID,
    user_id: uuid.UUID,
    number: str,
    status: str,
    total: int,
    courier: str | None = None,
    resi: str | None = None,
) -> None:
    """Hook for services/orders.py: paid, shipped, delivered, expired (R27)."""
    if status not in _ORDER_UPDATES:
        return
    title, body = _ORDER_UPDATES[status]
    via = ""
    if status == "shipped" and resi:
        via = f" lewat {courier.upper()} · resi {resi}" if courier else f" · resi {resi}"
    notify_users(
        session,
        [user_id],
        f"order_{status}",
        Payload(
            title=title,
            body=body.format(n=number, via=via),
            url=f"/akun/pesanan/{order_id}",
            tag=f"order-{number}",
        ),
    )
    if status == "paid":
        notify_staff(
            session,
            "new_order",
            Payload(
                title="Pesanan baru",
                body=f"{number} · {rupiah(total)}",
                url=f"/admin/orders/{order_id}",
                tag=f"new-order-{number}",
            ),
            urgency="high",
        )


def low_stock(session: AsyncSession, *, sku: str, name: str, stock: int, threshold: int) -> None:
    notify_staff(
        session,
        "low_stock",
        Payload(
            title="Stok menipis",
            body=f"{sku} ({name}) tinggal {stock}, batas {threshold}.",
            url=f"/admin/inventory?q={sku}",
            tag=f"low-stock-{sku}",
        ),
    )


async def contact_message(session: AsyncSession) -> None:
    """No name, email or text: the message itself stays in email and the database."""
    notify_staff(
        session,
        "contact_message",
        Payload(
            title="Pesan baru",
            body="Ada pesan baru dari formulir kontak. Cek email toko.",
            url="/admin",
            tag="contact",
        ),
    )


async def bad_signature(session: AsyncSession) -> None:
    """At most one alert an hour, so a flood of forged notifications can't flood phones."""
    hour = utcnow().astimezone(WIB).strftime("%Y%m%d%H")
    if not get_settings().push_enabled or not await alert_once(session, f"badsig:{hour}"):
        return
    notify_staff(
        session,
        "bad_signature",
        Payload(
            title="Notifikasi Midtrans ditolak",
            body="Ada notifikasi pembayaran dengan tanda tangan salah. Cek menu Pembayaran.",
            url="/admin/payments",
            tag="bad-signature",
        ),
    )


async def marketplace_failed(session: AsyncSession, platform: str, message: str) -> None:
    """Once a day per platform: the sync runs every 15 minutes."""
    day = utcnow().astimezone(WIB).date().isoformat()
    if not get_settings().push_enabled or not await alert_once(session, f"mpsync:{platform}:{day}"):
        return
    notify_staff(
        session,
        "marketplace_sync",
        Payload(
            title="Sinkronisasi marketplace gagal",
            body=f"{platform}: {message}"[:160],
            url="/admin/marketplace",
            tag=f"mpsync-{platform}",
        ),
    )


# ---------------------------------------------------------------- scheduled alerts


@dataclass
class AlertsResult:
    reminders: int = 0
    unprocessed: int = 0
    reorder: int = 0
    tokens: int = 0
    broadcasts: int = 0


async def remind_expiring(session: AsyncSession, now: datetime | None = None) -> int:
    """30 minutes before an unpaid order expires (R27). Runs from whatever runs first: the
    worker, the expire-orders and push-alerts jobs, or the shop's lazy sweep. Commits."""
    from app.models.orders import Order

    if not get_settings().push_enabled:
        return 0
    now = now or utcnow()
    rows = (
        await session.exec(
            select(Order.id, Order.user_id, Order.number, Order.payment_method).where(
                Order.status == "pending_payment",
                col(Order.expires_at) > now,
                col(Order.expires_at) <= now + REMINDER_BEFORE,
            )
        )
    ).all()
    sent = 0
    for order_id, user_id, number, method in rows:
        if method in INSTANT_METHODS or not await alert_once(session, f"expiry:{order_id}"):
            continue
        notify_users(
            session,
            [user_id],
            "order_expiring",
            Payload(
                title="Segera bayar pesananmu",
                body=f"Pesanan {number} kedaluwarsa dalam 30 menit.",
                url=f"/akun/pesanan/{order_id}",
                tag=f"order-{number}",
            ),
            ttl=REMINDER_TTL,
            urgency="high",
        )
        sent += 1
    await session.commit()
    return sent


async def run_alerts(session: AsyncSession, now: datetime | None = None) -> AlertsResult:
    """The time-based events: expiry reminders, paid-but-not-processed orders, reorder
    dates, platform connections about to expire, and due broadcasts. Idempotent."""
    from app.models.marketplace import MarketplaceConnection
    from app.models.orders import Order
    from app.services import marketplace

    settings = get_settings()
    out = AlertsResult()
    if not settings.push_enabled:
        return out
    now = now or utcnow()
    out.reminders = await remind_expiring(session, now)

    cutoff = now - timedelta(hours=settings.push_unprocessed_hours)
    # Only recent ones: turning push on must not page staff about every old order at once.
    late = (
        await session.exec(
            select(Order.id, Order.number, Order.total).where(
                Order.status == "paid",
                col(Order.paid_at) < cutoff,
                col(Order.paid_at) >= cutoff - UNPROCESSED_LOOKBACK,
            )
        )
    ).all()
    for order_id, number, total in late:
        if await alert_once(session, f"unprocessed:{order_id}"):
            notify_staff(
                session,
                "order_unprocessed",
                Payload(
                    title="Pesanan belum diproses",
                    body=f"{number} ({rupiah(total)}) sudah dibayar lebih dari "
                    f"{settings.push_unprocessed_hours} jam.",
                    url=f"/admin/orders/{order_id}",
                    tag=f"unprocessed-{number}",
                ),
            )
            out.unprocessed += 1

    today = now.astimezone(WIB).date()
    # Reorder dates move slowly and the forecast reads every variant: once an hour.
    if await alert_once(session, f"reorder-scan:{now.astimezone(WIB):%Y%m%d%H}"):
        for r in await marketplace.stock_rows(session, q=None):
            if r.reorder_date is None or r.reorder_date > today:
                continue
            if await alert_once(session, f"reorder:{r.variant_id}:{r.reorder_date}"):
                notify_staff(
                    session,
                    "reorder_due",
                    Payload(
                        title="Waktunya pesan ulang",
                        body=f"{r.sku} ({r.product_name}) sampai tanggal pesan ulang. "
                        f"Stok {r.stock}.",
                        url="/admin/marketplace",
                        tag=f"reorder-{r.sku}",
                    ),
                )
                out.reorder += 1

    soon = now + timedelta(days=3)
    conns = (
        await session.exec(
            select(MarketplaceConnection).where(
                MarketplaceConnection.status == "connected",
                col(MarketplaceConnection.refresh_expires_at) < soon,
            )
        )
    ).all()
    for c in conns:
        ends = c.refresh_expires_at
        if ends and await alert_once(session, f"mptoken:{c.platform}:{ends.date()}"):
            notify_staff(
                session,
                "marketplace_sync",
                Payload(
                    title="Koneksi marketplace hampir habis",
                    body=f"Koneksi {c.platform} berakhir "
                    f"{ends.astimezone(WIB):%d-%m-%Y %H:%M} WIB. Sambungkan ulang.",
                    url="/admin/marketplace",
                    tag=f"mptoken-{c.platform}",
                ),
            )
            out.tokens += 1
    await session.commit()
    out.broadcasts = await send_due_broadcasts(session, now)
    return out


# ---------------------------------------------------------------- broadcasts (A24)


def wib_day(at: datetime) -> str:
    return at.astimezone(WIB).date().isoformat()


async def send_broadcast(session: AsyncSession, broadcast: PushBroadcast) -> None:
    """Queue a broadcast. Flush only; the caller commits and the outbox does the rest."""
    broadcast.status = "sending"
    queue_broadcast(session, broadcast)
    await session.flush()


async def send_due_broadcasts(session: AsyncSession, now: datetime | None = None) -> int:
    """Scheduled broadcasts whose time has come (worker, Render cron, lazy sweep). Commits."""
    settings = get_settings()
    if not (settings.push_enabled and settings.push_broadcasts_enabled):
        return 0
    due = (
        await session.exec(
            select(PushBroadcast)
            .where(
                PushBroadcast.status == "scheduled",
                col(PushBroadcast.scheduled_at) <= (now or utcnow()),
            )
            .with_for_update(skip_locked=True)
        )
    ).all()
    for b in due:
        await send_broadcast(session, b)
    await session.commit()
    return len(due)


# ---------------------------------------------------------------- sending


@dataclass(frozen=True)
class Target:
    id: uuid.UUID
    endpoint: str
    p256dh: str
    auth: str


class PushSender(Protocol):
    async def send(self, target: Target, data: str, *, ttl: int, urgency: str) -> int:
        """The push service's HTTP status; 0 when it couldn't be reached."""
        ...


class WebPushSender:
    """pywebpush (RFC 8291 encryption, RFC 8292 VAPID) in a thread: it uses requests."""

    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _send_sync(self, target: Target, data: str, ttl: int, urgency: str) -> int:
        from pywebpush import (  # pyright: ignore[reportMissingTypeStubs]
            WebPushException,
            webpush,  # pyright: ignore[reportUnknownVariableType]
        )

        try:
            response: Any = webpush(
                subscription_info={
                    "endpoint": target.endpoint,
                    "keys": {"p256dh": target.p256dh, "auth": target.auth},
                },
                data=data,
                vapid_private_key=self._s.vapid_private_key,
                vapid_claims={"sub": self._s.vapid_subject},  # pywebpush adds aud and exp
                ttl=ttl,
                headers={"Urgency": urgency},
                timeout=10,
            )
            return int(response.status_code)
        except WebPushException as exc:
            resp: Any = getattr(exc, "response", None)
            return int(resp.status_code) if resp is not None else 0
        except Exception:  # network trouble: requests' own exceptions
            log.warning("push to %s failed", urlsplit(target.endpoint).hostname, exc_info=True)
            return 0

    async def send(self, target: Target, data: str, *, ttl: int, urgency: str) -> int:
        return await anyio.to_thread.run_sync(self._send_sync, target, data, ttl, urgency)


@dataclass
class RecordingPushSender:
    """Test double: keeps every push. `status` maps an endpoint to the answer to give."""

    sent: list[tuple[Target, dict[str, Any], int, str]] = field(default_factory=lambda: [])
    status: dict[str, int] = field(default_factory=lambda: {})

    async def send(self, target: Target, data: str, *, ttl: int, urgency: str) -> int:
        code = self.status.get(target.endpoint, 201)
        if 200 <= code < 300:
            self.sent.append((target, json.loads(data), ttl, urgency))
        return code

    def to(self, endpoint: str) -> list[dict[str, Any]]:
        return [p for t, p, _, _ in self.sent if t.endpoint == endpoint]


_sender_factory: Callable[[], PushSender] | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def configure(
    *,
    sender: Callable[[], PushSender] | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> None:
    """Tests and local runs swap the sender and the session factory here."""
    global _sender_factory, _session_factory
    _sender_factory, _session_factory = sender, session_factory


def get_push_sender() -> PushSender:
    return _sender_factory() if _sender_factory else WebPushSender(get_settings())


def _factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is not None:
        return _session_factory
    from app.core.db import SessionFactory

    return SessionFactory


@dataclass
class DeliveryResult:
    events: int = 0
    sent: int = 0
    delivered: int = 0
    gone: int = 0
    failed: int = 0


async def _is_staff_for(session: AsyncSession, user: User, section: str) -> bool:
    from app.core.permissions import has_permission
    from app.services.auth import role_names

    if not user.is_active:
        return False
    roles = await role_names(session, user.id)
    if SUPERADMIN_ROLE in roles:
        return True
    if user.staff_status != "active" or not roles:
        return False
    return await has_permission(session, user, section, "list")


async def _targets(session: AsyncSession, row: PushOutbox) -> list[PushSubscription]:
    base = select(PushSubscription).where(col(PushSubscription.disabled_at).is_(None))
    if row.target == "users":
        ids = [uuid.UUID(u) for u in row.user_ids]
        return list(
            (
                await session.exec(
                    base.where(
                        col(PushSubscription.user_id).in_(ids),
                        col(PushSubscription.categories).contains(["orders"]),
                    )
                )
            ).all()
        )
    if row.target == "test":
        stmt = base.where(col(PushSubscription.user_id).in_([uuid.UUID(u) for u in row.user_ids]))
        if row.endpoint:
            stmt = stmt.where(PushSubscription.endpoint == row.endpoint)
        return list((await session.exec(stmt)).all())
    if row.target == "broadcast":
        return list(
            (
                await session.exec(
                    base.join(User, col(User.id) == col(PushSubscription.user_id)).where(
                        col(User.is_active).is_(True),
                        col(PushSubscription.categories).contains(["promo"]),
                    )
                )
            ).all()
        )
    # staff: RBAC checked now, per person (D26).
    subs = list(
        (
            await session.exec(base.where(col(PushSubscription.categories).contains([row.event])))
        ).all()
    )
    allowed: dict[uuid.UUID, bool] = {}
    for user_id in {s.user_id for s in subs}:
        user = await session.get(User, user_id)
        allowed[user_id] = user is not None and await _is_staff_for(
            session, user, row.section or ""
        )
    return [s for s in subs if allowed[s.user_id]]


async def _icon(session: AsyncSession) -> str:
    """The store logo (A17) as the notification icon; the favicon when there's none."""
    try:
        from app.integrations.storage import get_storage
        from app.schemas.brand import BrandData
        from app.services import brand

        data = BrandData.model_validate((await brand.get_published(session)).data)
        logo, _ = await brand.logos(session, get_storage(), data)
        if logo is not None:
            return logo.urls.get("400") or logo.src
    except Exception:
        log.debug("no brand logo for push icons", exc_info=True)
    return "/favicon.ico"


_run_lock = asyncio.Lock()


async def deliver_pending(
    factory: async_sessionmaker[AsyncSession] | None = None,
    sender: PushSender | None = None,
    *,
    batch: int = 20,
) -> DeliveryResult:
    """Send everything queued and committed. Safe to run from several processes."""
    factory = factory or _factory()
    sender = sender or get_push_sender()
    result = DeliveryResult()
    async with _run_lock:
        icon: str | None = None
        while True:
            async with factory() as session:
                rows = list(
                    (
                        await session.exec(
                            select(PushOutbox)
                            .where(col(PushOutbox.sent_at).is_(None))
                            .order_by(col(PushOutbox.created_at))
                            .limit(batch)
                            .with_for_update(skip_locked=True)
                        )
                    ).all()
                )
                if not rows:
                    break
                now = utcnow()
                for r in rows:
                    r.sent_at = now  # claimed: sent at most once
                ids = [r.id for r in rows]
                await session.commit()
            for row_id in ids:
                async with factory() as session:
                    row = await session.get(PushOutbox, row_id)
                    if row is None:
                        continue
                    if icon is None:
                        icon = await _icon(session)
                    counts = await _send_one(session, sender, row, icon)
                    await session.commit()
                result.events += 1
                result.sent += counts.sent
                result.delivered += counts.delivered
                result.gone += counts.gone
                result.failed += counts.failed
    return result


async def _send_one(
    session: AsyncSession, sender: PushSender, row: PushOutbox, icon: str
) -> DeliveryResult:
    counts = DeliveryResult(events=1)
    created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=UTC)
    if created + timedelta(seconds=row.ttl) < utcnow():
        row.result = {"skipped": "expired"}
        await _finish_broadcast(session, row, counts)
        return counts
    targets = await _targets(session, row)
    data = json.dumps({**row.payload, "icon": icon}, ensure_ascii=False)
    limit = asyncio.Semaphore(10)

    async def one(sub: PushSubscription) -> tuple[PushSubscription, int]:
        async with limit:
            target = Target(sub.id, sub.endpoint, sub.p256dh, sub.auth)
            return sub, await sender.send(target, data, ttl=row.ttl, urgency=row.urgency)

    now = utcnow()
    for sub, code in await asyncio.gather(*(one(s) for s in targets)):
        counts.sent += 1
        if 200 <= code < 300:
            counts.delivered += 1
            sub.failures, sub.last_sent_at = 0, now
        elif code in (404, 410):
            counts.gone += 1
            await session.delete(sub)  # the browser unsubscribed or the keys changed
        else:
            counts.failed += 1
            sub.failures += 1
            if sub.failures >= MAX_FAILURES:
                sub.disabled_at = now
    row.result = {
        "sent": counts.sent,
        "delivered": counts.delivered,
        "gone": counts.gone,
        "failed": counts.failed,
    }
    await _finish_broadcast(session, row, counts)
    return counts


async def _finish_broadcast(session: AsyncSession, row: PushOutbox, counts: DeliveryResult) -> None:
    if row.broadcast_id is None:
        return
    b = await session.get(PushBroadcast, row.broadcast_id)
    if b is None:
        return
    b.status, b.sent_at = "sent", utcnow()
    b.recipients, b.delivered = counts.sent, counts.delivered
    b.failed = counts.failed + counts.gone
    author = await session.get(User, b.created_by) if b.created_by else None
    # Every send is in the activity log (A24, D27), with its counts.
    session.add(
        AdminActivity(
            user_id=b.created_by,
            user_email=author.email if author else None,
            menu_key="content",
            action="push_broadcast",
            entity="push_broadcast",
            entity_id=str(b.id),
            method="JOB",
            path="/api/v1/admin/content/push",
            status_code=200,
            details={
                "title": b.title,
                "recipients": b.recipients,
                "delivered": b.delivered,
                "failed": b.failed,
            },
        )
    )


# ---------------------------------------------------------------- after-commit trigger

_tasks: set[asyncio.Task[Any]] = set()


async def _deliver_quietly() -> None:
    try:
        await deliver_pending()
    except Exception:
        log.exception("push delivery failed")


def kick() -> None:
    """Start a delivery run in this process (PUSH_DELIVERY=background)."""
    settings = get_settings()
    if settings.push_delivery != "background" or not settings.push_enabled:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(_deliver_quietly())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def drain() -> None:
    """Tests: wait for background delivery runs to finish."""
    while _tasks:
        await asyncio.gather(*list(_tasks), return_exceptions=True)


@sa_event.listens_for(Session, "after_commit")
def _after_commit(session: Session) -> None:
    if session.info.pop(_KICK, False):
        kick()


@sa_event.listens_for(Session, "after_rollback")
def _after_rollback(session: Session) -> None:
    session.info.pop(_KICK, None)
