"""Data retention (R25, A20, D40).

Business data is kept at least `data_retention.years` (N) years. N can't be
shorter than the longest product warranty, and no product can get a warranty
longer than N. A monthly job deletes what is older than N years:

- orders in a final status (delivered, completed, cancelled, expired, refunded)
  untouched for N years, with their items, status history, payments and voucher
  redemptions (FK cascade). This removes the customer's address snapshot too;
- raw Midtrans and KiriminAja notification logs;
- imported marketplace orders (R24), with their items;
- stock movements and sales events.

The admin activity log is NOT covered: it keeps its own fixed 18 months (D27).
Continuous aggregates keep their daily totals, which hold no personal data.
"""

import calendar
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy import func
from sqlmodel import SQLModel, col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_scalar
from app.core.errors import AppError
from app.models.base import utcnow
from app.models.catalog import Product, StockMovement
from app.models.marketplace import MarketplaceOrder
from app.models.orders import Order, PaymentNotification, SalesEvent
from app.models.retention import DEFAULT_RETENTION_YEARS, DataRetention
from app.models.shipping import ShippingNotification

log = logging.getLogger(__name__)

MIN_YEARS, MAX_YEARS = 1, 50
FINAL_ORDER_STATUSES = ("delivered", "completed", "cancelled", "expired", "refunded")


async def get_setting(session: AsyncSession) -> DataRetention:
    """The single row; created with the default if a database doesn't have it yet."""
    row = await session.get(DataRetention, 1)
    if row is None:
        row = DataRetention(id=1, years=DEFAULT_RETENTION_YEARS)
        session.add(row)
        await session.flush()
    return row


@dataclass(frozen=True)
class LongestWarranty:
    months: int
    product_name: str | None


async def longest_warranty(session: AsyncSession) -> LongestWarranty:
    """Across every product that isn't deleted, drafts included."""
    row = (
        await session.exec(
            select(Product.warranty_months, Product.name)
            .where(col(Product.deleted_at).is_(None))
            .order_by(col(Product.warranty_months).desc(), col(Product.name))
            .limit(1)
        )
    ).first()
    if row is None or row[0] == 0:
        return LongestWarranty(0, None)
    return LongestWarranty(row[0], row[1])


async def check_warranty(session: AsyncSession, months: int) -> None:
    """Refuse a product warranty longer than the retention period (R25)."""
    years = (await get_setting(session)).years
    if months > years * 12:
        raise AppError(
            "WARRANTY_EXCEEDS_RETENTION",
            f"Garansi {months} bulan lebih lama dari masa simpan data {years} tahun "
            f"({years * 12} bulan). Perpanjang masa simpan data dulu di Retensi Data.",
            422,
            {"warranty_months": months, "retention_years": years, "field": "warranty_months"},
        )


async def set_years(session: AsyncSession, years: int, user_id: uuid.UUID) -> DataRetention:
    if not MIN_YEARS <= years <= MAX_YEARS:
        raise AppError(
            "VALIDATION_ERROR", f"Masa simpan harus {MIN_YEARS} sampai {MAX_YEARS} tahun.", 422
        )
    longest = await longest_warranty(session)
    if years * 12 < longest.months:
        raise AppError(
            "RETENTION_BELOW_WARRANTY",
            f"Masa simpan {years} tahun lebih pendek dari garansi terpanjang: "
            f"{longest.product_name} ({longest.months} bulan). "
            f"Minimal {-(-longest.months // 12)} tahun.",
            422,
            {
                "years": years,
                "min_years": -(-longest.months // 12),
                "warranty_months": longest.months,
                "product_name": longest.product_name,
                "field": "years",
            },
        )
    row = await get_setting(session)
    row.years, row.updated_by, row.updated_at = years, user_id, utcnow()
    await session.flush()
    return row


def cutoff_for(now: datetime, years: int) -> datetime:
    """`now` minus whole calendar years (29 Feb → 28 Feb)."""
    year = now.year - years
    day = min(now.day, calendar.monthrange(year, now.month)[1])
    return now.replace(year=year, day=day)


def _table(model: type[SQLModel]) -> sa.Table:
    return cast(sa.Table, model.__table__)  # pyright: ignore[reportAttributeAccessIssue]


def _targets(cutoff: datetime) -> list[tuple[str, sa.Table, sa.ColumnElement[bool]]]:
    """(name, table, condition) for everything the job removes. Order matters for FKs."""
    orders = _table(Order)
    notes = _table(PaymentNotification)
    ship = _table(ShippingNotification)
    moves = _table(StockMovement)
    sales = _table(SalesEvent)
    market = _table(MarketplaceOrder)
    return [
        (
            "orders",
            orders,
            sa.and_(
                orders.c.created_at < cutoff,
                orders.c.updated_at < cutoff,
                orders.c.status.in_(FINAL_ORDER_STATUSES),
            ),
        ),
        ("payment_notifications", notes, notes.c.received_at < cutoff),
        ("shipping_notifications", ship, ship.c.received_at < cutoff),
        (
            "marketplace_orders",
            market,
            sa.and_(market.c.ordered_at < cutoff, market.c.updated_at < cutoff),
        ),
        ("stock_movements", moves, moves.c.created_at < cutoff),
        ("sales_events", sales, sales.c.time < cutoff),
    ]


async def preview(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """How many rows the job would remove right now."""
    years = (await get_setting(session)).years
    cutoff = cutoff_for(now or utcnow(), years)
    out: dict[str, int] = {}
    for name, table, cond in _targets(cutoff):
        out[name] = int(
            await fetch_scalar(session, sa.select(func.count()).select_from(table).where(cond)) or 0
        )
    return out


async def purge(session: AsyncSession, now: datetime | None = None) -> dict[str, Any]:
    """The monthly job. Owns its transaction (not an admin request)."""
    now = now or utcnow()
    setting = await get_setting(session)
    years = setting.years
    cutoff = cutoff_for(now, years)
    removed: dict[str, int] = {}
    conn = await session.connection()
    for name, table, cond in _targets(cutoff):
        result = await conn.execute(sa.delete(table).where(cond))
        removed[name] = int(result.rowcount)  # pyright: ignore[reportAttributeAccessIssue, reportUnknownArgumentType]
    summary: dict[str, Any] = {"years": years, "cutoff": cutoff.isoformat(), "removed": removed}
    setting = await get_setting(session)
    setting.last_run_at, setting.last_run_result = now, summary
    await session.commit()
    if any(removed.values()):
        log.info("data retention: %s", summary)
    return summary
