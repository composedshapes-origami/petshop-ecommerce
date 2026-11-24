"""Sales reports from the continuous aggregates only (A8, A9, A12, D5).

Never GROUP BY over orders here: `sales_daily` and `sales_by_variant_daily`
(migration 0008) are the source. The one exception is the ads attribution
report (A21, D42): attribution is a per-order label the aggregates don't carry,
so it groups paid `orders` by `paid_at` (indexed), capped at 2 years like the rest.
Inputs are WIB dates, turned into UTC instants for the bucket comparison.
"""

import datetime as dt
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func
from sqlmodel import col
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.models.catalog import Product, ProductVariant
from app.models.orders import PAID_STATUSES, Order
from app.schemas.reports import (
    AttributionReport,
    AttributionRow,
    AttributionTotals,
    BestBy,
    BestLevel,
    BestSeller,
    BestSellersReport,
    Dashboard,
    Granularity,
    SalesPoint,
    SalesReport,
)
from app.services import attribution

WIB = dt.timezone(dt.timedelta(hours=7), "WIB")
MAX_DAYS = 731

sales_daily = sa.table(
    "sales_daily",
    sa.column("day", sa.DateTime(timezone=True)),
    sa.column("orders", sa.BigInteger),
    sa.column("items", sa.BigInteger),
    sa.column("gross", sa.BigInteger),
    sa.column("discount", sa.BigInteger),
    sa.column("product_revenue", sa.BigInteger),
    sa.column("revenue", sa.BigInteger),
)
sales_by_variant = sa.table(
    "sales_by_variant_daily",
    sa.column("day", sa.DateTime(timezone=True)),
    sa.column("product_id", sa.Uuid),
    sa.column("variant_id", sa.Uuid),
    sa.column("quantity", sa.BigInteger),
    sa.column("revenue", sa.BigInteger),
)


def today_wib(now: dt.datetime | None = None) -> dt.date:
    return (now or dt.datetime.now(dt.UTC)).astimezone(WIB).date()


def wib_range(date_from: dt.date, date_to: dt.date) -> tuple[dt.datetime, dt.datetime]:
    if date_to < date_from:
        raise AppError("INVALID_RANGE", "Tanggal akhir harus sesudah tanggal awal.", 422)
    if (date_to - date_from).days >= MAX_DAYS:
        raise AppError("RANGE_TOO_LONG", "Rentang maksimal 2 tahun.", 422)
    start = dt.datetime.combine(date_from, dt.time(), WIB)
    end = dt.datetime.combine(date_to + dt.timedelta(days=1), dt.time(), WIB)
    return start.astimezone(dt.UTC), end.astimezone(dt.UTC)


def _period_start(day: dt.date, granularity: Granularity) -> dt.date:
    if granularity == "week":
        return day - dt.timedelta(days=day.weekday())  # Monday
    if granularity == "month":
        return day.replace(day=1)
    return day


def _periods(date_from: dt.date, date_to: dt.date, granularity: Granularity) -> list[dt.date]:
    out: list[dt.date] = []
    d = _period_start(date_from, granularity)
    while d <= date_to:
        out.append(d)
        if granularity == "day":
            d += dt.timedelta(days=1)
        elif granularity == "week":
            d += dt.timedelta(days=7)
        else:
            d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return out


def _point(period: dt.date, r: dict[str, Any] | None) -> SalesPoint:
    r = r or {}
    orders = int(r.get("orders") or 0)
    revenue = int(r.get("revenue") or 0)
    return SalesPoint(
        period=period,
        orders=orders,
        items=int(r.get("items") or 0),
        revenue=revenue,
        product_revenue=int(r.get("product_revenue") or 0),
        discount=int(r.get("discount") or 0),
        average_order_value=revenue // orders if orders > 0 else 0,
    )


async def sales_report(
    session: AsyncSession, date_from: dt.date, date_to: dt.date, granularity: Granularity
) -> SalesReport:
    start, end = wib_range(date_from, date_to)
    rows = await fetch_rows(
        session,
        sa.select(sales_daily)
        .where(sales_daily.c.day >= start, sales_daily.c.day < end)
        .order_by(sales_daily.c.day),
    )
    buckets: dict[dt.date, dict[str, int]] = {}
    keys = ("orders", "items", "revenue", "product_revenue", "discount")
    for r in rows:
        m = r._mapping  # pyright: ignore[reportPrivateUsage]
        period = _period_start(m["day"].astimezone(WIB).date(), granularity)
        b = buckets.setdefault(period, dict.fromkeys(keys, 0))
        for k in keys:
            b[k] += int(m[k] or 0)
    points = [_point(p, buckets.get(p)) for p in _periods(date_from, date_to, granularity)]
    totals_raw = {k: sum(int(b[k]) for b in buckets.values()) for k in keys}
    return SalesReport(
        date_from=date_from,
        date_to=date_to,
        granularity=granularity,
        points=points,
        totals=_point(date_from, totals_raw),
    )


async def best_sellers(
    session: AsyncSession,
    date_from: dt.date,
    date_to: dt.date,
    *,
    by: BestBy,
    level: BestLevel,
    limit: int,
) -> BestSellersReport:
    start, end = wib_range(date_from, date_to)
    s = sales_by_variant
    pt = sa.inspect(Product).local_table
    vt = sa.inspect(ProductVariant).local_table
    qty = func.sum(s.c.quantity).label("quantity")
    rev = func.sum(s.c.revenue).label("revenue")
    window = (s.c.day >= start) & (s.c.day < end)
    if level == "product":
        stmt = (
            sa.select(s.c.product_id, pt.c.name.label("product_name"), qty, rev)
            .join(pt, pt.c.id == s.c.product_id)
            .where(window)
            .group_by(s.c.product_id, pt.c.name)
        )
    else:
        stmt = (
            sa.select(
                s.c.product_id,
                pt.c.name.label("product_name"),
                s.c.variant_id,
                vt.c.name.label("variant_name"),
                vt.c.sku,
                qty,
                rev,
            )
            .join(pt, pt.c.id == s.c.product_id)
            .join(vt, vt.c.id == s.c.variant_id)
            .where(window)
            .group_by(s.c.product_id, pt.c.name, s.c.variant_id, vt.c.name, vt.c.sku)
        )
    metric = qty if by == "quantity" else rev
    other = rev if by == "quantity" else qty
    stmt = (
        stmt.having(func.sum(s.c.quantity) > 0).order_by(metric.desc(), other.desc()).limit(limit)
    )
    rows = await fetch_rows(session, stmt)
    items: list[BestSeller] = []
    for rank, r in enumerate(rows, start=1):
        m = r._mapping  # pyright: ignore[reportPrivateUsage]
        items.append(
            BestSeller(
                rank=rank,
                product_id=m["product_id"],
                product_name=m["product_name"],
                variant_id=m.get("variant_id"),
                variant_name=m.get("variant_name"),
                sku=m.get("sku"),
                quantity=int(m["quantity"]),
                revenue=int(m["revenue"]),
            )
        )
    return BestSellersReport(date_from=date_from, date_to=date_to, by=by, level=level, items=items)


async def dashboard(session: AsyncSession, now: dt.datetime | None = None) -> Dashboard:
    today = today_wib(now)
    month = await sales_report(session, today.replace(day=1), today, "month")
    last30 = await sales_report(session, today - dt.timedelta(days=29), today, "day")
    ot = sa.inspect(Order).local_table
    vt = sa.inspect(ProductVariant).local_table
    pt = sa.inspect(Product).local_table

    async def count(stmt: sa.Select[Any]) -> int:
        return int(await fetch_scalar(session, stmt) or 0)

    awaiting = await count(sa.select(func.count()).select_from(ot).where(ot.c.status == "paid"))
    pending = await count(
        sa.select(func.count()).select_from(ot).where(ot.c.status == "pending_payment")
    )
    low = await count(
        sa.select(func.count())
        .select_from(vt)
        .join(pt, pt.c.id == vt.c.product_id)
        .where(
            vt.c.is_active,
            vt.c.deleted_at.is_(None),
            pt.c.deleted_at.is_(None),
            vt.c.stock <= vt.c.low_stock_threshold,
        )
    )
    today_point = last30.points[-1]
    return Dashboard(
        today_revenue=today_point.revenue,
        today_orders=today_point.orders,
        month_revenue=month.totals.revenue,
        month_orders=month.totals.orders,
        awaiting_processing=awaiting,
        pending_payment=pending,
        low_stock_variants=low,
        last_30_days=last30.points,
    )


ATTRIBUTION_ROWS = 200


async def attribution_report(
    session: AsyncSession, date_from: dt.date, date_to: dt.date
) -> AttributionReport:
    """Paid orders and revenue by first-touch source / medium / campaign (A21, R26, D42)."""
    start, end = wib_range(date_from, date_to)
    source = attribution.source_expr().label("source")
    medium = attribution.medium_expr().label("medium")
    campaign: sa.Label[str | None] = col(Order.utm_campaign).label("campaign")  # pyright: ignore[reportUnknownMemberType]
    stmt = (
        sa.select(
            source,
            medium,
            campaign,
            func.count().label("orders"),
            func.coalesce(func.sum(col(Order.total)), 0).label("revenue"),
        )
        .where(
            col(Order.status).in_(PAID_STATUSES),
            col(Order.paid_at) >= start,
            col(Order.paid_at) < end,
        )
        .group_by(source, medium, campaign)
    )
    rows = [r._mapping for r in await fetch_rows(session, stmt)]  # pyright: ignore[reportPrivateUsage]
    total_orders = sum(int(m["orders"]) for m in rows)
    total_revenue = sum(int(m["revenue"]) for m in rows)
    direct = sum(
        int(m["orders"])
        for m in rows
        if m["source"] == attribution.DIRECT and m["campaign"] is None
    )
    out = sorted(
        (
            AttributionRow(
                source=m["source"],
                medium=m["medium"],
                campaign=m["campaign"],
                orders=int(m["orders"]),
                revenue=int(m["revenue"]),
                average_order_value=int(m["revenue"]) // int(m["orders"]),
                share=int(m["revenue"]) / total_revenue if total_revenue else 0.0,
            )
            for m in rows
        ),
        key=lambda r: (-r.revenue, -r.orders, r.source, r.medium, r.campaign or ""),
    )
    return AttributionReport(
        date_from=date_from,
        date_to=date_to,
        rows=out[:ATTRIBUTION_ROWS],
        totals=AttributionTotals(
            orders=total_orders, revenue=total_revenue, attributed_orders=total_orders - direct
        ),
    )
