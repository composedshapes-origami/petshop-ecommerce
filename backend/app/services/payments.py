"""Payment monitoring (A5). Read-only: nothing here changes money (D8)."""

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.core.text import like_pattern
from app.models.orders import Order, Payment, PaymentNotification
from app.schemas.common import PageParams
from app.schemas.orders import NotificationRead, PaymentRead


async def list_payments(
    session: AsyncSession,
    page: PageParams,
    *,
    q: str | None,
    status: str | None,
    method: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    limit: int | None = None,
) -> tuple[list[PaymentRead], int]:
    pt = sa.inspect(Payment).local_table
    ot = sa.inspect(Order).local_table
    stmt = sa.select(pt, ot.c.number.label("order_number")).join(ot, ot.c.id == pt.c.order_id)
    if q:
        like = like_pattern(q)
        stmt = stmt.where(
            or_(ot.c.number.ilike(like, escape="\\"), pt.c.transaction_id.ilike(like, escape="\\"))
        )
    if status:
        stmt = stmt.where(pt.c.status == status)
    if method:
        stmt = stmt.where(pt.c.method == method)
    if date_from:
        stmt = stmt.where(pt.c.created_at >= date_from)
    if date_to:
        stmt = stmt.where(pt.c.created_at < date_to)
    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(stmt.subquery())))
    stmt = stmt.order_by(pt.c.created_at.desc(), pt.c.id)
    stmt = stmt.limit(limit) if limit else stmt.offset(page.offset).limit(page.page_size)
    rows = await fetch_rows(session, stmt)
    return [PaymentRead.model_validate(dict(r._mapping)) for r in rows], total  # pyright: ignore[reportPrivateUsage]


async def get_payment(
    session: AsyncSession, payment_id: uuid.UUID
) -> tuple[PaymentRead, list[NotificationRead]]:
    payment = await session.get(Payment, payment_id)
    if payment is None:
        raise AppError("NOT_FOUND", "Pembayaran tidak ditemukan.", 404)
    order = await session.get(Order, payment.order_id)
    notes = await notifications_for_order(session, payment.order_id)
    read = PaymentRead.model_validate(payment).model_copy(
        update={"order_number": order.number if order else None}
    )
    return read, notes


async def notifications_for_order(
    session: AsyncSession, order_id: uuid.UUID
) -> list[NotificationRead]:
    rows = (
        await session.exec(
            select(PaymentNotification)
            .where(PaymentNotification.order_id == order_id)
            .order_by(col(PaymentNotification.received_at))
        )
    ).all()
    return [NotificationRead.model_validate(n) for n in rows]


async def list_notifications(
    session: AsyncSession,
    page: PageParams,
    *,
    result: str | None,
    signature_valid: bool | None,
    q: str | None,
) -> tuple[list[NotificationRead], int]:
    stmt = select(PaymentNotification)
    if result:
        stmt = stmt.where(PaymentNotification.result == result)
    if signature_valid is not None:
        stmt = stmt.where(PaymentNotification.signature_valid == signature_valid)
    if q:
        stmt = stmt.where(col(PaymentNotification.order_number).ilike(like_pattern(q), escape="\\"))
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    rows = (
        await session.exec(
            stmt.order_by(col(PaymentNotification.received_at).desc())
            .offset(page.offset)
            .limit(page.page_size)
        )
    ).all()
    return [NotificationRead.model_validate(n) for n in rows], total
