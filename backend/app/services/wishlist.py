"""Server wishlist (P16, R7). Only products that are on sale can be added or shown."""

import uuid
from collections.abc import Sequence
from typing import cast

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.models.base import utcnow
from app.models.catalog import Product
from app.models.wishlist import WishlistItem

MAX_ITEMS = 200


async def _live_ids(session: AsyncSession, ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
    if not ids:
        return set()
    rows = await session.exec(
        select(Product.id).where(
            col(Product.id).in_(list(ids)),
            col(Product.is_active),
            col(Product.deleted_at).is_(None),
        )
    )
    return set(rows.all())


async def list_ids(session: AsyncSession, user_id: uuid.UUID) -> list[uuid.UUID]:
    rows = await session.exec(
        select(WishlistItem.product_id)
        .join(Product, col(Product.id) == col(WishlistItem.product_id))
        .where(
            WishlistItem.user_id == user_id,
            col(Product.is_active),
            col(Product.deleted_at).is_(None),
        )
        .order_by(col(WishlistItem.created_at).desc(), col(WishlistItem.product_id))
    )
    return list(rows.all())


async def _count(session: AsyncSession, user_id: uuid.UUID) -> int:
    return len(
        (
            await session.exec(
                select(WishlistItem.product_id).where(WishlistItem.user_id == user_id)
            )
        ).all()
    )


async def _add(session: AsyncSession, user_id: uuid.UUID, ids: Sequence[uuid.UUID]) -> None:
    if not ids:
        return
    now = utcnow()
    conn = await session.connection()
    await conn.execute(
        pg_insert(cast(sa.Table, sa.inspect(WishlistItem).local_table))
        .values([{"user_id": user_id, "product_id": i, "created_at": now} for i in ids])
        .on_conflict_do_nothing()
    )


async def add(session: AsyncSession, user_id: uuid.UUID, product_id: uuid.UUID) -> None:
    if not await _live_ids(session, [product_id]):
        raise AppError("NOT_FOUND", "Produk tidak ditemukan.", 404)
    if await _count(session, user_id) >= MAX_ITEMS:
        raise AppError("WISHLIST_FULL", f"Wishlist maksimal {MAX_ITEMS} produk.", 409)
    await _add(session, user_id, [product_id])
    await session.commit()


async def remove(session: AsyncSession, user_id: uuid.UUID, product_id: uuid.UUID) -> None:
    await session.exec(
        delete(WishlistItem).where(
            col(WishlistItem.user_id) == user_id, col(WishlistItem.product_id) == product_id
        )
    )
    await session.commit()


async def merge(
    session: AsyncSession, user_id: uuid.UUID, product_ids: Sequence[uuid.UUID]
) -> list[uuid.UUID]:
    """After login: a guest's saved products join the account's; hidden ones are skipped."""
    live = await _live_ids(session, list(dict.fromkeys(product_ids)))
    room = MAX_ITEMS - await _count(session, user_id)
    # keep the guest's order; ids already saved cost no room, but counting them is harmless
    take = [i for i in dict.fromkeys(product_ids) if i in live][: max(room, 0)]
    await _add(session, user_id, take)
    await session.commit()
    return await list_ids(session, user_id)
