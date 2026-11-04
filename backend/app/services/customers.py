"""Customer database (A6). Spend counts paid orders that weren't refunded."""

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.core.text import like_pattern
from app.models.auth import User
from app.models.orders import PAID_STATUSES, Address, Order
from app.schemas.common import PageParams
from app.schemas.orders import AddressRead, CustomerListItem, CustomerRead, CustomerSort
from app.services import orders as order_service


def _base(
    q: str | None, date_from: datetime | None, date_to: datetime | None
) -> sa.Select[*tuple[Any, ...]]:
    ut = sa.inspect(User).local_table
    ot = sa.inspect(Order).local_table
    paid = ot.c.status.in_(PAID_STATUSES)
    agg = (
        sa.select(
            ot.c.user_id,
            func.count().filter(paid).label("order_count"),
            func.coalesce(func.sum(ot.c.total).filter(paid), 0).label("total_spend"),
            func.max(ot.c.created_at).label("last_order_at"),
            func.count().filter(ot.c.status == "refunded").label("refunded_count"),
        )
        .group_by(ot.c.user_id)
        .subquery()
    )
    stmt = (
        sa.select(
            ut.c.id,
            ut.c.email,
            ut.c.name,
            ut.c.phone,
            ut.c.is_active,
            ut.c.created_at,
            func.coalesce(agg.c.order_count, 0).label("order_count"),
            func.coalesce(agg.c.total_spend, 0).label("total_spend"),
            agg.c.last_order_at,
            func.coalesce(agg.c.refunded_count, 0).label("refunded_count"),
        )
        .select_from(ut)
        .join(agg, agg.c.user_id == ut.c.id, isouter=True)
        # Customers are people without admin access; staff who also shop show up too
        # once they have an order.
        .where(or_(ut.c.staff_status == "none", agg.c.order_count > 0))
    )
    if q:
        like = like_pattern(q)
        stmt = stmt.where(
            or_(
                ut.c.email.ilike(like, escape="\\"),
                ut.c.name.ilike(like, escape="\\"),
                ut.c.phone.ilike(like, escape="\\"),
            )
        )
    if date_from:
        stmt = stmt.where(ut.c.created_at >= date_from)
    if date_to:
        stmt = stmt.where(ut.c.created_at < date_to)
    return stmt


def _item(r: sa.Row[*tuple[Any, ...]]) -> CustomerListItem:
    m = r._mapping  # pyright: ignore[reportPrivateUsage]
    return CustomerListItem(
        id=m["id"],
        email=m["email"],
        name=m["name"],
        phone=m["phone"],
        is_active=m["is_active"],
        order_count=int(m["order_count"]),
        total_spend=int(m["total_spend"]),
        last_order_at=m["last_order_at"],
        created_at=m["created_at"],
    )


async def list_customers(
    session: AsyncSession,
    page: PageParams,
    *,
    q: str | None,
    sort: CustomerSort,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int | None = None,
) -> tuple[list[CustomerListItem], int]:
    sub = _base(q, date_from, date_to).subquery()
    order_by = {
        "newest": [sub.c.created_at.desc()],
        "spend_desc": [sub.c.total_spend.desc()],
        "last_order_desc": [sub.c.last_order_at.desc().nulls_last()],
        "orders_desc": [sub.c.order_count.desc()],
        "email": [sub.c.email.asc()],
    }[sort]
    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(sub)))
    stmt = sa.select(sub).order_by(*order_by, sub.c.id)
    stmt = stmt.limit(limit) if limit else stmt.offset(page.offset).limit(page.page_size)
    return [_item(r) for r in await fetch_rows(session, stmt)], total


async def get_customer(session: AsyncSession, user_id: uuid.UUID) -> CustomerRead:
    sub = _base(None, None, None).subquery()
    rows = await fetch_rows(session, sa.select(sub).where(sub.c.id == user_id))
    if not rows:
        raise AppError("NOT_FOUND", "Pelanggan tidak ditemukan.", 404)
    row = rows[0]
    base = _item(row)
    addresses = (
        await session.exec(
            select(Address)
            .where(Address.user_id == user_id)
            .order_by(col(Address.is_default).desc(), col(Address.created_at))
        )
    ).all()
    recent, _ = await order_service.list_orders(
        session,
        PageParams(page=1, page_size=10),
        user_id=user_id,
        q=None,
        status=None,
        payment_method=None,
        shipping_tier=None,
        date_from=None,
        date_to=None,
    )
    return CustomerRead(
        **base.model_dump(),
        average_order_value=base.total_spend // base.order_count if base.order_count else 0,
        refunded_count=int(row._mapping["refunded_count"]),  # pyright: ignore[reportPrivateUsage]
        addresses=[AddressRead.model_validate(a) for a in addresses],
        recent_orders=recent,
    )
