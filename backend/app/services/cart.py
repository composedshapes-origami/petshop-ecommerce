"""Carts (R8, R12, D7).

Guests keep `{variantId, qty}` in the browser and ask `preview()` for fresh
prices and stock. Logged-in customers have a server cart. After login the
guest cart is `merge()`d in: quantities add up, capped at stock, and inactive
variants are skipped, each with an adjustment the page can show.
Prices are never taken from the browser.
"""

import uuid
from dataclasses import dataclass
from typing import cast

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.core.ids import new_id
from app.integrations.storage import ObjectStorage
from app.models.base import utcnow
from app.models.cart import Cart, CartItem
from app.models.catalog import Category, Product, ProductVariant
from app.models.content import Media
from app.schemas.cart import (
    MAX_QTY,
    CartAdjustment,
    CartItemIn,
    CartLine,
    CartRead,
    LineStatus,
    MergeRead,
)
from app.schemas.content import ProductImageRead
from app.services.media import media_read
from app.services.shop import covers


@dataclass(frozen=True)
class Sellable:
    """A variant with what decides whether it can be bought right now."""

    variant: ProductVariant
    product: Product | None
    visible: bool
    """Product and variant active and not deleted, category (and parent) not hidden (D29)."""


async def load_variants(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, Sellable]:
    if not ids:
        return {}
    parent = aliased(Category)
    rows = (
        await session.exec(
            select(ProductVariant, Product, Category, parent)
            .join(Product, col(Product.id) == col(ProductVariant.product_id))
            .join(Category, col(Category.id) == col(Product.category_id), isouter=True)
            .join(parent, col(parent.id) == col(Category.parent_id), isouter=True)
            .where(col(ProductVariant.id).in_(set(ids)))
        )
    ).all()
    out: dict[uuid.UUID, Sellable] = {}
    for v, p, c_, pc_ in rows:
        c = cast(Category | None, c_)  # outer joins
        pc = cast(Category | None, pc_)
        visible = (
            v.is_active
            and v.deleted_at is None
            and p.is_active
            and p.deleted_at is None
            and (c is None or c.is_active)
            and (pc is None or pc.is_active)
        )
        out[v.id] = Sellable(v, p, visible)
    return out


async def _images(
    session: AsyncSession, storage: ObjectStorage, found: dict[uuid.UUID, Sellable]
) -> dict[uuid.UUID, ProductImageRead]:
    """The variant's own photo, else the product cover (R2)."""
    product_ids = list({s.variant.product_id for s in found.values()})
    by_product = await covers(session, storage, product_ids)
    by_media = {i.media_id: i for imgs in by_product.values() for i in imgs}
    extra = [
        s.variant.image_id
        for s in found.values()
        if s.variant.image_id and s.variant.image_id not in by_media
    ]
    if extra:
        for m in (await session.exec(select(Media).where(col(Media.id).in_(extra)))).all():
            read = media_read(m, storage)
            by_media[m.id] = ProductImageRead(
                media_id=m.id, position=0, alt=m.alt, urls=read.urls, src=read.src
            )
    out: dict[uuid.UUID, ProductImageRead] = {}
    for vid, s in found.items():
        img = by_media.get(s.variant.image_id) if s.variant.image_id else None
        cover = by_product.get(s.variant.product_id)
        if img or cover:
            out[vid] = img or cover[0]  # pyright: ignore[reportOptionalSubscript]
    return out


def _status(s: Sellable | None, requested: int) -> tuple[LineStatus, int]:
    if s is None or not s.visible:
        return "unavailable", 0
    if s.variant.stock <= 0:
        return "out_of_stock", 0
    if s.variant.stock < requested:
        return "reduced", s.variant.stock
    return "ok", requested


async def build(
    session: AsyncSession,
    storage: ObjectStorage,
    wanted: list[tuple[uuid.UUID, int, int | None]],
) -> CartRead:
    """`(variant_id, quantity, price_seen)` → lines with fresh prices and stock (R8)."""
    found = await load_variants(session, [w[0] for w in wanted])
    images = await _images(session, storage, found)
    lines: list[CartLine] = []
    for variant_id, requested, seen in wanted:
        s = found.get(variant_id)
        status, qty = _status(s, requested)
        v = s.variant if s else None
        p = s.product if s else None
        lines.append(
            CartLine(
                variant_id=variant_id,
                product_id=p.id if p else None,
                product_name=p.name if p and s and s.visible else "Produk tidak tersedia",
                product_slug=p.slug if p and s and s.visible else None,
                variant_name=v.name if v else "",
                sku=v.sku if v else "",
                image=images.get(variant_id) if s and s.visible else None,
                unit_price=v.price if v else 0,
                compare_at_price=v.compare_at_price if v else None,
                price_changed_from=seen if v and seen is not None and seen != v.price else None,
                quantity=qty,
                requested_quantity=requested,
                stock=max(v.stock, 0) if v and s and s.visible else 0,
                line_total=(v.price * qty) if v else 0,
                weight_grams=(v.weight_grams * qty) if v else 0,
                status=status,
            )
        )
    return CartRead(
        lines=lines,
        item_count=sum(line.quantity for line in lines),
        subtotal=sum(line.line_total for line in lines),
        weight_grams=sum(line.weight_grams for line in lines),
        ready=bool(lines) and all(line.status == "ok" for line in lines),
    )


def _dedupe(items: list[CartItemIn]) -> list[tuple[uuid.UUID, int]]:
    """The same variant twice adds up (old app versions, two tabs), capped per line."""
    totals: dict[uuid.UUID, int] = {}
    for i in items:
        totals[i.variant_id] = min(MAX_QTY, totals.get(i.variant_id, 0) + i.quantity)
    return list(totals.items())


async def preview(
    session: AsyncSession, storage: ObjectStorage, items: list[CartItemIn]
) -> CartRead:
    """The guest cart with fresh names, prices and stock (D7). Nothing is stored."""
    return await build(session, storage, [(vid, q, None) for vid, q in _dedupe(items)])


# ---------------------------------------------------------------- server cart


async def get_cart(
    session: AsyncSession, user_id: uuid.UUID, *, create: bool = False
) -> Cart | None:
    cart = (await session.exec(select(Cart).where(Cart.user_id == user_id))).first()
    if cart is None and create:
        # Two tabs merging at once: the unique user_id makes the loser re-read.
        stmt = (
            insert(Cart)
            .values(id=new_id(), user_id=user_id)
            .on_conflict_do_nothing(index_elements=["user_id"])
        )
        await session.exec(stmt)  # pyright: ignore[reportCallIssue, reportArgumentType]
        cart = (await session.exec(select(Cart).where(Cart.user_id == user_id))).first()
    return cart


async def items_of(session: AsyncSession, cart: Cart | None) -> list[CartItem]:
    if cart is None:
        return []
    return list(
        (
            await session.exec(
                select(CartItem)
                .where(CartItem.cart_id == cart.id)
                .order_by(col(CartItem.created_at), col(CartItem.id))
            )
        ).all()
    )


async def read(session: AsyncSession, storage: ObjectStorage, user_id: uuid.UUID) -> CartRead:
    items = await items_of(session, await get_cart(session, user_id))
    return await build(session, storage, [(i.variant_id, i.quantity, i.price_seen) for i in items])


async def _sellable(session: AsyncSession, variant_id: uuid.UUID) -> ProductVariant:
    s = (await load_variants(session, [variant_id])).get(variant_id)
    if s is None or not s.visible:
        raise AppError("VARIANT_UNAVAILABLE", "Produk ini sudah tidak dijual.", 409)
    return s.variant


async def _lines_by_variant(session: AsyncSession, cart: Cart) -> dict[uuid.UUID, CartItem]:
    return {
        i.variant_id: i
        for i in (
            await session.exec(
                select(CartItem)
                .where(CartItem.cart_id == cart.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).all()
    }


async def add(
    session: AsyncSession,
    storage: ObjectStorage,
    user_id: uuid.UUID,
    variant_id: uuid.UUID,
    qty: int,
) -> CartRead:
    """Adds to the line, capped at stock and 99. Out of stock can't be added (R4)."""
    v = await _sellable(session, variant_id)
    if v.stock <= 0:
        raise AppError("OUT_OF_STOCK", "Stok habis.", 409, {"stock": 0})
    cart = await get_cart(session, user_id, create=True)
    assert cart is not None
    line = (await _lines_by_variant(session, cart)).get(variant_id)
    new_qty = min(MAX_QTY, v.stock, (line.quantity if line else 0) + qty)
    if line:
        line.quantity, line.price_seen, line.updated_at = new_qty, v.price, utcnow()
    else:
        session.add(
            CartItem(cart_id=cart.id, variant_id=variant_id, quantity=new_qty, price_seen=v.price)
        )
    cart.updated_at = utcnow()
    await session.commit()
    return await read(session, storage, user_id)


async def set_quantity(
    session: AsyncSession,
    storage: ObjectStorage,
    user_id: uuid.UUID,
    variant_id: uuid.UUID,
    qty: int,
) -> CartRead:
    """Sets the line; 0 removes it. More than stock is refused so the page can say so."""
    cart = await get_cart(session, user_id)
    line = (await _lines_by_variant(session, cart)).get(variant_id) if cart else None
    if line is None:
        raise AppError("NOT_FOUND", "Barang tidak ada di keranjang.", 404)
    if qty == 0:
        await session.delete(line)
    else:
        s = (await load_variants(session, [variant_id])).get(variant_id)
        if s is None or not s.visible:
            raise AppError("VARIANT_UNAVAILABLE", "Produk ini sudah tidak dijual.", 409)
        if qty > s.variant.stock:
            raise AppError(
                "OUT_OF_STOCK", "Stok tidak cukup.", 409, {"stock": max(s.variant.stock, 0)}
            )
        line.quantity, line.price_seen, line.updated_at = qty, s.variant.price, utcnow()
    await session.commit()
    return await read(session, storage, user_id)


async def remove(
    session: AsyncSession, storage: ObjectStorage, user_id: uuid.UUID, variant_id: uuid.UUID
) -> CartRead:
    cart = await get_cart(session, user_id)
    if cart:
        await session.exec(
            delete(CartItem).where(
                col(CartItem.cart_id) == cart.id, col(CartItem.variant_id) == variant_id
            )
        )
        await session.commit()
    return await read(session, storage, user_id)


async def merge(
    session: AsyncSession, storage: ObjectStorage, user_id: uuid.UUID, items: list[CartItemIn]
) -> MergeRead:
    """D7: guest items into the server cart. Quantities add up, capped at stock (and 99).

    Inactive or deleted variants are skipped; every change from what the guest
    had is returned as an adjustment, so nothing disappears silently (R12).
    """
    wanted = _dedupe(items)
    adjustments: list[CartAdjustment] = []
    if wanted:
        cart = await get_cart(session, user_id, create=True)
        assert cart is not None
        existing = await _lines_by_variant(session, cart)
        found = await load_variants(session, [vid for vid, _ in wanted])
        now = utcnow()
        for vid, qty in wanted:
            s = found.get(vid)
            line = existing.get(vid)
            name = f"{s.product.name} {s.variant.name}".strip() if s and s.product else ""
            if s is None or not s.visible:
                adjustments.append(
                    CartAdjustment(
                        variant_id=vid, name=name, requested=qty, quantity=0, reason="unavailable"
                    )
                )
                continue
            v = s.variant
            have = line.quantity if line else 0
            target = min(MAX_QTY, have + qty)
            capped = min(target, max(v.stock, 0))
            if capped < target:
                adjustments.append(
                    CartAdjustment(
                        variant_id=vid,
                        name=name,
                        requested=target,
                        quantity=capped,
                        reason="out_of_stock" if capped == 0 else "reduced",
                    )
                )
            if capped == 0:
                if line:
                    await session.delete(line)
                continue
            if line:
                line.quantity, line.price_seen, line.updated_at = capped, v.price, now
            else:
                session.add(
                    CartItem(cart_id=cart.id, variant_id=vid, quantity=capped, price_seen=v.price)
                )
        cart.updated_at = now
        await session.commit()
    return MergeRead(cart=await read(session, storage, user_id), adjustments=adjustments)


async def clear(session: AsyncSession, user_id: uuid.UUID) -> None:
    """After checkout, inside its transaction. Flush only."""
    cart = await get_cart(session, user_id)
    if cart:
        await session.exec(delete(CartItem).where(col(CartItem.cart_id) == cart.id))
        await session.flush()
