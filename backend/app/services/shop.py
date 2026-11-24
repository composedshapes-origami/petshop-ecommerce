"""Public catalog queries (P2-P5, P19, R5, R22). Read-only, nothing is written here."""

import uuid
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.core.text import like_pattern
from app.integrations.storage import ObjectStorage
from app.models.catalog import Category, Product, ProductVariant
from app.models.content import Media, ProductImage
from app.models.orders import SalesEvent
from app.schemas.common import PageParams
from app.schemas.content import ProductImageRead
from app.schemas.shop import (
    ShopCategory,
    ShopFacets,
    ShopFilters,
    ShopProduct,
    ShopProductCard,
    ShopVariant,
)
from app.services.media import media_read

_pt = sa.inspect(Product).local_table
_vt = sa.inspect(ProductVariant).local_table
_ct = sa.inspect(Category).local_table
_se = sa.inspect(SalesEvent).local_table


def percent_off(price: int, compare_at: int | None) -> int | None:
    if compare_at is None or compare_at <= price:
        return None
    return round((compare_at - price) * 100 / compare_at)


def _aggregate() -> Any:
    """Per product: price range, stock and sale info over active variants only."""
    return (
        sa.select(
            _vt.c.product_id.label("pid"),
            func.min(_vt.c.price).label("min_price"),
            func.max(_vt.c.price).label("max_price"),
            func.coalesce(func.sum(_vt.c.stock), 0).label("total_stock"),
            func.bool_or(_vt.c.compare_at_price.is_not(None)).label("on_sale"),
        )
        .where(_vt.c.deleted_at.is_(None), _vt.c.is_active)
        .group_by(_vt.c.product_id)
        .subquery()
    )


def _visible_products(agg: Any) -> Any:
    """Active, not deleted, with ≥ 1 active variant, and not under a hidden category (D29)."""
    parent = _ct.alias("parent")
    return (
        sa.select(
            _pt.c.id,
            _pt.c.name,
            _pt.c.slug,
            _pt.c.brand,
            _pt.c.pet_type,
            _pt.c.short_description,
            _pt.c.created_at,
            _ct.c.name.label("category_name"),
            agg.c.min_price,
            agg.c.max_price,
            agg.c.total_stock,
            agg.c.on_sale,
        )
        .select_from(_pt)
        .join(agg, agg.c.pid == _pt.c.id)
        .join(_ct, _ct.c.id == _pt.c.category_id, isouter=True)
        .join(parent, parent.c.id == _ct.c.parent_id, isouter=True)
        .where(
            _pt.c.is_active,
            _pt.c.deleted_at.is_(None),
            or_(_ct.c.id.is_(None), _ct.c.is_active),
            or_(parent.c.id.is_(None), parent.c.is_active),
        )
    )


def _pet_clause(pet_type: str) -> Any:
    return _pt.c.pet_type.in_([pet_type, "both"])


async def _category_ids(session: AsyncSession, slug: str) -> list[uuid.UUID]:
    c = (await session.exec(select(Category).where(Category.slug == slug))).first()
    if c is None or not c.is_active:
        return []
    kids = (
        await session.exec(
            select(Category.id).where(Category.parent_id == c.id, col(Category.is_active))
        )
    ).all()
    return [c.id, *kids]


async def covers(
    session: AsyncSession, storage: ObjectStorage, product_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[ProductImageRead]]:
    """Ordered images per product, in one query."""
    if not product_ids:
        return {}
    rows = (
        await session.exec(
            select(ProductImage, Media)
            .join(Media, col(Media.id) == col(ProductImage.media_id))
            .where(col(ProductImage.product_id).in_(product_ids))
            .order_by(col(ProductImage.product_id), col(ProductImage.position))
        )
    ).all()
    out: dict[uuid.UUID, list[ProductImageRead]] = {}
    for img, m in rows:
        read = media_read(m, storage)
        out.setdefault(img.product_id, []).append(
            ProductImageRead(
                media_id=m.id,
                position=img.position,
                alt=img.alt or m.alt,
                urls=read.urls,
                src=read.src,
            )
        )
    return out


def _card(
    r: Any, images: list[ProductImageRead], sale: tuple[int | None, int | None]
) -> ShopProductCard:
    compare_at, percent = sale
    return ShopProductCard(
        id=r.id,
        name=r.name,
        slug=r.slug,
        brand=r.brand,
        category_name=r.category_name,
        pet_type=r.pet_type,
        short_description=r.short_description,
        cover=images[0] if images else None,
        min_price=r.min_price,
        max_price=r.max_price,
        compare_at_price=compare_at,
        discount_percent=percent,
        on_sale=bool(r.on_sale),
        in_stock=int(r.total_stock) > 0,
    )


async def _sale_info(
    session: AsyncSession, product_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[int | None, int | None]]:
    """Compare-at and % off of the variant with the biggest discount, per product."""
    if not product_ids:
        return {}
    rows = (
        await session.exec(
            select(ProductVariant).where(
                col(ProductVariant.product_id).in_(product_ids),
                col(ProductVariant.deleted_at).is_(None),
                col(ProductVariant.is_active),
                col(ProductVariant.compare_at_price).is_not(None),
            )
        )
    ).all()
    best: dict[uuid.UUID, tuple[int | None, int | None]] = {}
    for v in rows:
        pct = percent_off(v.price, v.compare_at_price)
        if pct is None:
            continue
        if v.product_id not in best or pct > (best[v.product_id][1] or 0):
            best[v.product_id] = (v.compare_at_price, pct)
    return best


async def list_products(
    session: AsyncSession, storage: ObjectStorage, page: PageParams, f: ShopFilters
) -> tuple[list[ShopProductCard], int]:
    agg = _aggregate()
    stmt = _visible_products(agg)
    if f.q:
        like = like_pattern(f.q)
        sku_hit = (
            sa.select(_vt.c.id)
            .where(
                _vt.c.product_id == _pt.c.id,
                _vt.c.deleted_at.is_(None),
                _vt.c.sku.ilike(like, escape="\\"),
            )
            .exists()
        )
        stmt = stmt.where(
            or_(
                _pt.c.name.ilike(like, escape="\\"),
                _pt.c.brand.ilike(like, escape="\\"),
                _pt.c.tags.contains([f.q.strip().lower()]),
                sku_hit,
            )
        )
    if f.category:
        ids = await _category_ids(session, f.category)
        stmt = stmt.where(_pt.c.category_id.in_(ids))  # empty list → no rows, as intended
    if f.pet_type:
        stmt = stmt.where(_pet_clause(f.pet_type))
    if f.brand:
        stmt = stmt.where(func.lower(_pt.c.brand) == f.brand.lower())
    if f.min_price is not None:
        stmt = stmt.where(agg.c.max_price >= f.min_price)
    if f.max_price is not None:
        stmt = stmt.where(agg.c.min_price <= f.max_price)
    if f.in_stock:
        stmt = stmt.where(agg.c.total_stock > 0)
    if f.on_sale:
        stmt = stmt.where(agg.c.on_sale)

    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(stmt.subquery())))

    if f.sort == "best_selling":
        sold = (
            sa.select(_se.c.product_id.label("spid"), func.sum(_se.c.quantity).label("sold"))
            .group_by(_se.c.product_id)
            .subquery()
        )
        stmt = stmt.join(sold, sold.c.spid == _pt.c.id, isouter=True)
        order = [func.coalesce(sold.c.sold, 0).desc(), _pt.c.created_at.desc()]
    else:
        order = {
            "newest": [_pt.c.created_at.desc()],
            "price_asc": [agg.c.min_price.asc(), _pt.c.created_at.desc()],
            "price_desc": [agg.c.max_price.desc(), _pt.c.created_at.desc()],
        }[f.sort]
    rows = await fetch_rows(
        session, stmt.order_by(*order, _pt.c.id).offset(page.offset).limit(page.page_size)
    )
    ids = [r.id for r in rows]
    images = await covers(session, storage, ids)
    sales = await _sale_info(session, ids)
    return [_card(r, images.get(r.id, []), sales.get(r.id, (None, None))) for r in rows], total


async def get_product(session: AsyncSession, storage: ObjectStorage, slug: str) -> ShopProduct:
    agg = _aggregate()
    stmt = (
        _visible_products(agg)
        .add_columns(
            _pt.c.description,
            _pt.c.tags,
            _pt.c.seo_title,
            _pt.c.meta_description,
            _ct.c.slug.label("cat_slug"),
        )
        .where(_pt.c.slug == slug)
    )
    rows = await fetch_rows(session, stmt)
    if not rows:
        raise AppError("NOT_FOUND", "Produk tidak ditemukan.", 404)
    r = rows[0]
    images = (await covers(session, storage, [r.id])).get(r.id, [])
    by_media = {i.media_id: i for i in images}
    sale = (await _sale_info(session, [r.id])).get(r.id, (None, None))
    variants = (
        await session.exec(
            select(ProductVariant)
            .where(
                ProductVariant.product_id == r.id,
                col(ProductVariant.deleted_at).is_(None),
                col(ProductVariant.is_active),
            )
            .order_by(col(ProductVariant.position), col(ProductVariant.created_at))
        )
    ).all()
    variant_media: dict[uuid.UUID, ProductImageRead] = {}
    extra = [v.image_id for v in variants if v.image_id and v.image_id not in by_media]
    if extra:
        for m in (await session.exec(select(Media).where(col(Media.id).in_(extra)))).all():
            read = media_read(m, storage)
            variant_media[m.id] = ProductImageRead(
                media_id=m.id, position=0, alt=m.alt, urls=read.urls, src=read.src
            )
    card = _card(r, images, sale)
    return ShopProduct(
        **card.model_dump(),
        description=r.description,
        tags=list(r.tags),
        category_slug=r.cat_slug,
        seo_title=r.seo_title,
        meta_description=r.meta_description,
        variants=[
            ShopVariant(
                id=v.id,
                sku=v.sku,
                name=v.name,
                price=v.price,
                compare_at_price=v.compare_at_price,
                discount_percent=percent_off(v.price, v.compare_at_price),
                weight_grams=v.weight_grams,
                stock=v.stock,
                in_stock=v.stock > 0,
                image=by_media.get(v.image_id) or variant_media.get(v.image_id)
                if v.image_id
                else None,
            )
            for v in variants
        ],
        images=images,
    )


async def related(
    session: AsyncSession, storage: ObjectStorage, slug: str, limit: int = 4
) -> list[ShopProductCard]:
    """Same category first, then same pet type; never the product itself."""
    current = (await session.exec(select(Product).where(Product.slug == slug))).first()
    if current is None:
        raise AppError("NOT_FOUND", "Produk tidak ditemukan.", 404)
    agg = _aggregate()
    base = _visible_products(agg).where(_pt.c.id != current.id)
    same_cat = _pt.c.category_id == current.category_id if current.category_id else sa.false()
    pet = (
        _pt.c.pet_type.in_([current.pet_type, "both"]) if current.pet_type != "both" else sa.true()
    )
    rank = sa.case((same_cat, 0), else_=1)
    rows = await fetch_rows(
        session,
        base.where(or_(same_cat, pet))
        .order_by(rank, _pt.c.created_at.desc(), _pt.c.id)
        .limit(limit),
    )
    ids = [r.id for r in rows]
    images = await covers(session, storage, ids)
    sales = await _sale_info(session, ids)
    return [_card(r, images.get(r.id, []), sales.get(r.id, (None, None))) for r in rows]


async def list_categories(session: AsyncSession) -> list[ShopCategory]:
    agg = _aggregate()
    counts = (
        _visible_products(agg)
        .with_only_columns(_pt.c.category_id.label("cid"), func.count().label("n"))
        .group_by(_pt.c.category_id)
    )
    n_by = {r.cid: r.n for r in await fetch_rows(session, counts)}
    cats = (
        await session.exec(
            select(Category)
            .where(col(Category.is_active))
            .order_by(col(Category.position), col(Category.name))
        )
    ).all()
    active = {c.id for c in cats}
    out: list[ShopCategory] = []
    for c in cats:
        if c.parent_id is not None and c.parent_id not in active:
            continue
        own = n_by.get(c.id, 0)
        kids = sum(n_by.get(k.id, 0) for k in cats if k.parent_id == c.id)
        out.append(
            ShopCategory(
                id=c.id,
                name=c.name,
                slug=c.slug,
                parent_id=c.parent_id,
                pet_type=c.pet_type,  # pyright: ignore[reportArgumentType]
                description=c.description,
                seo_title=c.seo_title,
                meta_description=c.meta_description,
                product_count=own + kids,
            )
        )
    return out


async def facets(session: AsyncSession, pet_type: str | None) -> ShopFacets:
    agg = _aggregate()
    base = _visible_products(agg)
    if pet_type:
        base = base.where(_pet_clause(pet_type))
    brands = await fetch_rows(
        session,
        base.with_only_columns(_pt.c.brand).where(_pt.c.brand.is_not(None)).distinct(),
    )
    price = (
        await fetch_rows(
            session,
            base.with_only_columns(
                func.min(agg.c.min_price).label("lo"), func.max(agg.c.max_price).label("hi")
            ),
        )
    )[0]
    cats = await list_categories(session)
    if pet_type:
        cats = [c for c in cats if c.pet_type in (None, "both", pet_type)]
    return ShopFacets(
        categories=cats,
        brands=sorted({b.brand for b in brands}, key=str.lower),
        min_price=price.lo,
        max_price=price.hi,
    )


async def cards_by_ids(
    session: AsyncSession, storage: ObjectStorage, ids: list[uuid.UUID]
) -> list[ShopProductCard]:
    """Cards for these products, in the order given. Hidden or deleted ones are left out."""
    if not ids:
        return []
    rows = await fetch_rows(session, _visible_products(_aggregate()).where(_pt.c.id.in_(ids)))
    by_id = {r.id: r for r in rows}
    found = [i for i in dict.fromkeys(ids) if i in by_id]
    images = await covers(session, storage, found)
    sales = await _sale_info(session, found)
    return [_card(by_id[i], images.get(i, []), sales.get(i, (None, None))) for i in found]
