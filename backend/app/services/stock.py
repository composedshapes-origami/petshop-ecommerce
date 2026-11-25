"""The only code that changes stock (R4, D9).

Locks variant rows with `SELECT … FOR UPDATE` in id order (no deadlocks),
refuses to go below zero, and writes a `stock_movements` row per change.
Flush only; the caller's unit of work commits.
"""

import uuid
from dataclasses import dataclass

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.models.base import utcnow
from app.models.catalog import ProductVariant, StockMovement, StockReason
from app.services import push


@dataclass(frozen=True)
class StockChange:
    variant_id: uuid.UUID
    delta: int


async def lock_variants(
    session: AsyncSession, ids: list[uuid.UUID]
) -> dict[uuid.UUID, ProductVariant]:
    rows = (
        await session.exec(
            select(ProductVariant)
            .where(col(ProductVariant.id).in_(sorted(set(ids))))
            .order_by(col(ProductVariant.id))
            .with_for_update()
            # Re-read locked rows even if this session already loaded them; otherwise
            # the identity map hands back the stale stock and updates get lost.
            .execution_options(populate_existing=True)
        )
    ).all()
    return {v.id: v for v in rows}


async def apply(
    session: AsyncSession,
    changes: list[StockChange],
    reason: StockReason,
    *,
    user_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    marketplace_order_id: uuid.UUID | None = None,
    note: str = "",
) -> list[StockMovement]:
    variants = await lock_variants(session, [c.variant_id for c in changes])
    missing = [str(c.variant_id) for c in changes if c.variant_id not in variants]
    if missing:
        raise AppError("NOT_FOUND", "Varian tidak ditemukan.", 404, {"variants": missing})
    short = [
        {
            "variant_id": str(c.variant_id),
            "sku": variants[c.variant_id].sku,
            "stock": variants[c.variant_id].stock,
            "requested": -c.delta,
        }
        for c in changes
        if variants[c.variant_id].stock + c.delta < 0
    ]
    if short:
        raise AppError("OUT_OF_STOCK", "Stok tidak cukup.", 409, {"items": short})
    movements: list[StockMovement] = []
    for c in changes:
        if c.delta == 0:
            continue
        v = variants[c.variant_id]
        before = v.stock
        v.stock += c.delta
        if c.delta < 0 and before > v.low_stock_threshold >= v.stock:
            # Only when it crosses the line, so every later sale doesn't buzz again (R27).
            push.low_stock(
                session, sku=v.sku, name=v.name, stock=v.stock, threshold=v.low_stock_threshold
            )
        v.updated_at = utcnow()
        m = StockMovement(
            variant_id=v.id,
            delta=c.delta,
            stock_after=v.stock,
            reason=reason,
            note=note,
            user_id=user_id,
            order_id=order_id,
            marketplace_order_id=marketplace_order_id,
        )
        session.add(m)
        movements.append(m)
    await session.flush()
    return movements


async def set_stock(
    session: AsyncSession, variant_id: uuid.UUID, counted: int, *, user_id: uuid.UUID, note: str
) -> tuple[ProductVariant, StockMovement | None]:
    """Quick edit to a counted value: writes the difference as an `adjustment`."""
    variant = (await lock_variants(session, [variant_id])).get(variant_id)
    if variant is None:
        raise AppError("NOT_FOUND", "Varian tidak ditemukan.", 404)
    delta = counted - variant.stock
    moves = await apply(
        session, [StockChange(variant_id, delta)], "adjustment", user_id=user_id, note=note
    )
    return variant, (moves[0] if moves else None)
