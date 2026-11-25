"""Order lifecycle and admin queries (R18, A4, D8, D9).

Staff never set `paid` (only the Midtrans webhook via `apply_paid`) and never
`expired` (only the worker). Every change writes order_status_history.
Flush only; the admin request's AuditDep (or the webhook's own unit of
work) commits.
"""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func, or_, update
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.core.text import like_pattern
from app.models.auth import User
from app.models.base import utcnow
from app.models.orders import (
    PAID_STATUSES,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Payment,
    SalesEvent,
    StatusSource,
)
from app.models.vouchers import Voucher, VoucherRedemption
from app.schemas.common import PageParams
from app.schemas.orders import (
    OrderItemRead,
    OrderListItem,
    OrderRead,
    OrderSort,
    PaymentRead,
    StatusHistoryRead,
)
from app.services import attribution as attribution_service
from app.services import push
from app.services import stock as stock_service
from app.services.stock import StockChange

WIB = timedelta(hours=7)
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I

# What staff may do from each status (R18). `paid` comes only from the webhook.
ADMIN_ACTIONS: dict[str, tuple[str, ...]] = {
    "pending_payment": ("cancel",),
    "paid": ("processing", "refund"),
    "processing": ("ship", "refund"),
    "shipped": ("delivered", "refund"),
    "delivered": ("completed", "refund"),
    "completed": ("refund",),
    "cancelled": (),
    "expired": (),
    "refunded": (),
}

# ---------------------------------------------------------------- numbers


async def new_order_number(session: AsyncSession, now: datetime | None = None) -> str:
    """<prefix>-YYMMDD-XXXX in WIB, e.g. PSH-261113-AB12 (D6). Retries on a collision."""
    day = ((now or utcnow()) + WIB).strftime("%y%m%d")
    prefix = get_settings().order_number_prefix
    for _ in range(10):
        number = f"{prefix}-{day}-{''.join(secrets.choice(_ALPHABET) for _ in range(4))}"
        if (await session.exec(select(Order.id).where(Order.number == number))).first() is None:
            return number
    raise AppError("ORDER_NUMBER_EXHAUSTED", "Coba lagi sebentar.", 503)


# ---------------------------------------------------------------- transitions


async def get_order(session: AsyncSession, order_id: uuid.UUID, *, lock: bool = False) -> Order:
    stmt = select(Order).where(Order.id == order_id)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    order = (await session.exec(stmt)).first()
    if order is None:
        raise AppError("NOT_FOUND", "Pesanan tidak ditemukan.", 404)
    return order


def _require(order: Order, action: str) -> None:
    allowed = ADMIN_ACTIONS.get(order.status, ())
    if action not in allowed:
        raise AppError(
            "INVALID_TRANSITION",
            "Status pesanan tidak bisa diubah seperti itu.",
            409,
            {"status": order.status, "action": action, "allowed": list(allowed)},
        )


async def _move(
    session: AsyncSession,
    order: Order,
    to: OrderStatus,
    *,
    source: StatusSource,
    user_id: uuid.UUID | None,
    note: str = "",
) -> None:
    now = utcnow()
    session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=order.status,
            to_status=to,
            source=source,
            user_id=user_id,
            note=note,
        )
    )
    order.status = to
    order.updated_at = now
    stamp = {
        "paid": "paid_at",
        "shipped": "shipped_at",
        "delivered": "delivered_at",
        "completed": "completed_at",
        "cancelled": "cancelled_at",
        "refunded": "refunded_at",
    }.get(to)
    if stamp:
        setattr(order, stamp, now)
    await session.flush()
    # Sent after the commit, never inside this request (R27, D46).
    push.order_status_changed(
        session,
        order_id=order.id,
        user_id=order.user_id,
        number=order.number,
        status=to,
        total=order.total,
        courier=order.courier_code,
        resi=order.resi,
    )


async def _items(session: AsyncSession, order_id: uuid.UUID) -> list[OrderItem]:
    return list(
        (
            await session.exec(
                select(OrderItem).where(OrderItem.order_id == order_id).order_by(col(OrderItem.id))
            )
        ).all()
    )


async def order_items(session: AsyncSession, order_id: uuid.UUID) -> list[OrderItem]:
    return await _items(session, order_id)


async def _give_back_voucher(session: AsyncSession, order: Order) -> None:
    """A cancelled or expired order doesn't use up the voucher (R14)."""
    redemption = (
        await session.exec(
            select(VoucherRedemption).where(
                VoucherRedemption.order_id == order.id, col(VoucherRedemption.revoked_at).is_(None)
            )
        )
    ).first()
    if redemption is None:
        return
    redemption.revoked_at = utcnow()
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(Voucher)
        .where(col(Voucher.id) == redemption.voucher_id, col(Voucher.used_count) > 0)
        .values(used_count=Voucher.used_count - 1)
    )


async def set_status(
    session: AsyncSession, order: Order, to: str, user_id: uuid.UUID, note: str
) -> Order:
    _require(order, to)
    await _move(session, order, to, source="admin", user_id=user_id, note=note)  # pyright: ignore[reportArgumentType]
    return order


async def ship(
    session: AsyncSession,
    order: Order,
    resi: str,
    courier_code: str | None,
    user_id: uuid.UUID,
    note: str,
) -> Order:
    _require(order, "ship")
    order.resi = resi.upper()
    if courier_code:
        order.courier_code = courier_code
    await _move(
        session,
        order,
        "shipped",
        source="admin",
        user_id=user_id,
        note=note or f"Resi {order.resi}",
    )
    return order


async def update_resi(
    session: AsyncSession, order: Order, resi: str, courier_code: str | None
) -> Order:
    if order.status not in ("shipped", "delivered", "completed"):
        raise AppError("INVALID_TRANSITION", "Resi hanya bisa dikoreksi setelah dikirim.", 409)
    order.resi = resi.upper()
    if courier_code:
        order.courier_code = courier_code
    order.updated_at = utcnow()
    await session.flush()
    return order


async def release_order(
    session: AsyncSession,
    order: Order,
    to: OrderStatus,
    *,
    source: StatusSource,
    user_id: uuid.UUID | None,
    note: str,
) -> Order:
    """Cancel or expire an unpaid order: stock and voucher are given back (D9)."""
    if order.status != "pending_payment":
        raise AppError(
            "INVALID_TRANSITION",
            "Hanya pesanan yang belum dibayar yang bisa dibatalkan.",
            409,
            {
                "status": order.status,
                "action": "cancel",
                "allowed": list(ADMIN_ACTIONS[order.status]),
            },
        )
    items = await _items(session, order.id)
    await stock_service.apply(
        session,
        [StockChange(i.variant_id, i.quantity) for i in items],
        "release" if to == "expired" else "cancel",
        user_id=user_id,
        order_id=order.id,
        note=note,
    )
    await _give_back_voucher(session, order)
    await _move(session, order, to, source=source, user_id=user_id, note=note)
    return order


async def cancel(session: AsyncSession, order: Order, user_id: uuid.UUID, reason: str) -> Order:
    _require(order, "cancel")
    return await release_order(
        session, order, "cancelled", source="admin", user_id=user_id, note=reason
    )


def _sales_rows(order: Order, items: list[OrderItem], sign: int, at: datetime) -> list[SalesEvent]:
    return [
        SalesEvent(
            time=at,
            order_id=order.id,
            order_item_id=i.id,
            product_id=i.product_id,
            variant_id=i.variant_id,
            category_id=i.category_id,
            quantity=sign * i.quantity,
            gross=sign * i.line_total,
            discount=sign * i.discount_share,
            is_first_of_order=n == 0,
            order_total=sign * order.total if n == 0 else 0,
        )
        for n, i in enumerate(items)
    ]


async def apply_paid(
    session: AsyncSession, order: Order, *, method: str | None, at: datetime | None = None
) -> Order:
    """Called by the Midtrans webhook only (D8). Idempotent: a paid order stays as it is."""
    if order.status in PAID_STATUSES or order.status == "refunded":
        return order
    if order.status != "pending_payment":
        raise AppError("INVALID_TRANSITION", "Pesanan ini tidak menunggu pembayaran.", 409)
    when = at or utcnow()
    order.payment_method = method or order.payment_method
    await _move(session, order, "paid", source="webhook", user_id=None, note="Midtrans")
    order.paid_at = when
    for row in _sales_rows(order, await _items(session, order.id), +1, when):
        session.add(row)
    await session.flush()
    return order


async def refund(
    session: AsyncSession, order: Order, user_id: uuid.UUID, note: str, restock: bool
) -> Order:
    """Marks a refund made in the Midtrans dashboard (A4). Reports get negative rows (D5)."""
    _require(order, "refund")
    items = await _items(session, order.id)
    if restock:
        await stock_service.apply(
            session,
            [StockChange(i.variant_id, i.quantity) for i in items],
            "return",
            user_id=user_id,
            order_id=order.id,
            note=note,
        )
    await _move(session, order, "refunded", source="admin", user_id=user_id, note=note)
    for row in _sales_rows(order, items, -1, order.refunded_at or utcnow()):
        session.add(row)
    await session.flush()
    return order


async def set_admin_note(session: AsyncSession, order: Order, note: str) -> Order:
    order.admin_note, order.updated_at = note, utcnow()
    await session.flush()
    return order


# ---------------------------------------------------------------- reads


async def order_read(session: AsyncSession, order: Order) -> OrderRead:
    customer = await session.get(User, order.user_id)
    history = (
        await session.exec(
            select(OrderStatusHistory, User.email)
            .join(User, col(User.id) == col(OrderStatusHistory.user_id), isouter=True)
            .where(OrderStatusHistory.order_id == order.id)
            .order_by(col(OrderStatusHistory.created_at), col(OrderStatusHistory.id))
        )
    ).all()
    payments = (
        await session.exec(
            select(Payment).where(Payment.order_id == order.id).order_by(col(Payment.created_at))
        )
    ).all()
    return OrderRead(
        **order.model_dump(exclude={"voucher_id", "status"}),
        status=order.status,  # pyright: ignore[reportArgumentType]
        customer_email=customer.email if customer else "",
        customer_name=customer.name if customer else None,
        customer_phone=customer.phone if customer else None,
        items=[OrderItemRead.model_validate(i) for i in await _items(session, order.id)],
        history=[
            StatusHistoryRead.model_validate(h).model_copy(update={"user_email": email})
            for h, email in history
        ],
        payments=[
            PaymentRead.model_validate(p).model_copy(update={"order_number": order.number})
            for p in payments
        ],
        allowed_actions=list(ADMIN_ACTIONS.get(order.status, ())),
        attribution=attribution_service.read(order),
    )


def order_snapshot(order: Order) -> dict[str, object]:
    return {
        "status": order.status,
        "resi": order.resi,
        "courier_code": order.courier_code,
        "admin_note": order.admin_note,
    }


def _orders_query(
    *,
    q: str | None,
    status: OrderStatus | None,
    payment_method: str | None,
    shipping_tier: str | None,
    user_id: uuid.UUID | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> sa.Select[*tuple[Any, ...]]:
    ot = sa.inspect(Order).local_table
    ut = sa.inspect(User).local_table
    it = sa.inspect(OrderItem).local_table
    counts = (
        sa.select(it.c.order_id, func.sum(it.c.quantity).label("item_count"))
        .group_by(it.c.order_id)
        .subquery()
    )
    stmt = (
        sa.select(
            ot,
            ut.c.email.label("customer_email"),
            ut.c.name.label("customer_name"),
            counts.c.item_count,
        )
        .join(ut, ut.c.id == ot.c.user_id)
        .join(counts, counts.c.order_id == ot.c.id, isouter=True)
    )
    if q:
        like = like_pattern(q)
        stmt = stmt.where(
            or_(
                ot.c.number.ilike(like, escape="\\"),
                ot.c.resi.ilike(like, escape="\\"),
                ut.c.email.ilike(like, escape="\\"),
                ut.c.name.ilike(like, escape="\\"),
            )
        )
    if status:
        stmt = stmt.where(ot.c.status == status)
    if payment_method:
        stmt = stmt.where(ot.c.payment_method == payment_method)
    if shipping_tier:
        stmt = stmt.where(ot.c.shipping_tier == shipping_tier)
    if user_id:
        stmt = stmt.where(ot.c.user_id == user_id)
    if date_from:
        stmt = stmt.where(ot.c.created_at >= date_from)
    if date_to:
        stmt = stmt.where(ot.c.created_at < date_to)
    return stmt


def _list_item(r: sa.Row[*tuple[Any, ...]]) -> OrderListItem:
    m = r._mapping  # pyright: ignore[reportPrivateUsage]
    return OrderListItem(
        id=m["id"],
        number=m["number"],
        status=m["status"],
        customer_email=m["customer_email"],
        customer_name=m["customer_name"],
        item_count=int(m["item_count"] or 0),
        total=m["total"],
        payment_method=m["payment_method"],
        shipping_tier=m["shipping_tier"],
        courier_code=m["courier_code"],
        resi=m["resi"],
        created_at=m["created_at"],
        paid_at=m["paid_at"],
    )


async def list_orders(
    session: AsyncSession, page: PageParams, *, sort: OrderSort = "newest", **filters: object
) -> tuple[list[OrderListItem], int]:
    stmt = _orders_query(**filters)  # type: ignore[arg-type]
    ot = sa.inspect(Order).local_table
    order_by = {
        "newest": [ot.c.created_at.desc()],
        "oldest": [ot.c.created_at.asc()],
        "total_desc": [ot.c.total.desc()],
        "total_asc": [ot.c.total.asc()],
    }[sort]
    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(stmt.subquery())))
    rows = await fetch_rows(
        session, stmt.order_by(*order_by, ot.c.id).offset(page.offset).limit(page.page_size)
    )
    return [_list_item(r) for r in rows], total


async def all_orders(
    session: AsyncSession, *, limit: int, **filters: object
) -> list[OrderListItem]:
    """For Excel export (A10): same filters, capped."""
    ot = sa.inspect(Order).local_table
    stmt = _orders_query(**filters)  # type: ignore[arg-type]
    rows = await fetch_rows(session, stmt.order_by(ot.c.created_at.desc()).limit(limit))
    return [_list_item(r) for r in rows]


def to_utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)
