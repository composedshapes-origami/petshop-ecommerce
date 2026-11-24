"""Catalog admin logic (A1-A3, R1-R4). Flush only; AuditDep commits (D27)."""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy import and_, func, or_
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.core.text import like_pattern, slugify
from app.integrations.storage import ObjectStorage
from app.models.base import utcnow
from app.models.catalog import Category, Product, ProductVariant
from app.models.content import Media, ProductImage
from app.schemas.catalog import (
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    InventoryItem,
    ProductCreate,
    ProductListItem,
    ProductRead,
    ProductSort,
    ProductUpdate,
    VariantCreate,
    VariantRead,
    VariantUpdate,
)
from app.schemas.common import PageParams
from app.schemas.content import ProductImageIn, ProductImageRead
from app.services import retention
from app.services import stock as stock_service
from app.services.media import media_read, require_media
from app.services.stock import StockChange

# ---------------------------------------------------------------- helpers


async def _unique_slug(
    session: AsyncSession,
    model: type[Category] | type[Product],
    wanted: str,
    except_id: uuid.UUID | None,
) -> str:
    base = slugify(wanted)
    slug, n = base, 1
    while True:
        stmt = select(model.id).where(model.slug == slug)
        if except_id:
            stmt = stmt.where(model.id != except_id)
        if (await session.exec(stmt)).first() is None:
            return slug
        n += 1
        slug = f"{base[:110]}-{n}"


async def _slug_or_conflict(
    session: AsyncSession,
    model: type[Category] | type[Product],
    slug: str,
    except_id: uuid.UUID | None,
) -> str:
    stmt = select(model.id).where(model.slug == slug)
    if except_id:
        stmt = stmt.where(model.id != except_id)
    if (await session.exec(stmt)).first() is not None:
        raise AppError("SLUG_TAKEN", "Slug sudah dipakai.", 409, {"slug": slug})
    return slug


async def _sku_free(
    session: AsyncSession, skus: Sequence[str], except_id: uuid.UUID | None = None
) -> None:
    if len(set(skus)) != len(skus):
        raise AppError("SKU_TAKEN", "Ada SKU yang ganda.", 409)
    stmt = select(ProductVariant.sku).where(col(ProductVariant.sku).in_(list(skus)))
    if except_id:
        stmt = stmt.where(ProductVariant.id != except_id)
    taken = list((await session.exec(stmt)).all())
    if taken:
        raise AppError("SKU_TAKEN", "SKU sudah dipakai.", 409, {"skus": taken})


def _is_low(v: ProductVariant) -> bool:
    return v.is_active and v.stock <= v.low_stock_threshold


# ---------------------------------------------------------------- categories


async def list_categories(session: AsyncSession) -> list[CategoryRead]:
    counts = dict(
        (
            await session.exec(
                select(Product.category_id, func.count())
                .where(col(Product.deleted_at).is_(None))
                .group_by(col(Product.category_id))
            )
        ).all()
    )
    rows = (
        await session.exec(
            select(Category).order_by(
                col(Category.parent_id).nulls_first(), col(Category.position), col(Category.name)
            )
        )
    ).all()
    return [
        CategoryRead.model_validate(c).model_copy(update={"product_count": counts.get(c.id, 0)})
        for c in rows
    ]


async def get_category(session: AsyncSession, category_id: uuid.UUID) -> Category:
    c = await session.get(Category, category_id)
    if c is None:
        raise AppError("NOT_FOUND", "Kategori tidak ditemukan.", 404)
    return c


async def category_read(session: AsyncSession, c: Category) -> CategoryRead:
    count = (
        await session.exec(
            select(func.count())
            .select_from(Product)
            .where(Product.category_id == c.id, col(Product.deleted_at).is_(None))
        )
    ).one()
    return CategoryRead.model_validate(c).model_copy(update={"product_count": count})


async def _check_parent(
    session: AsyncSession, category_id: uuid.UUID | None, parent_id: uuid.UUID | None
) -> None:
    if parent_id is None:
        return
    if parent_id == category_id:
        raise AppError("INVALID_PARENT", "Kategori tidak bisa menjadi induk dirinya sendiri.", 422)
    parent = await get_category(session, parent_id)
    if parent.parent_id is not None:
        raise AppError("CATEGORY_TOO_DEEP", "Kategori maksimal 2 tingkat.", 422)
    if category_id is not None:
        has_children = (
            await session.exec(select(Category.id).where(Category.parent_id == category_id))
        ).first()
        if has_children:
            raise AppError(
                "CATEGORY_TOO_DEEP",
                "Kategori yang punya sub-kategori tidak bisa dipindah ke bawah.",
                422,
            )


async def create_category(session: AsyncSession, body: CategoryCreate) -> Category:
    await _check_parent(session, None, body.parent_id)
    slug = (
        await _slug_or_conflict(session, Category, body.slug, None)
        if body.slug
        else await _unique_slug(session, Category, body.name, None)
    )
    c = Category(**body.model_dump(exclude={"slug"}), slug=slug)
    session.add(c)
    await session.flush()
    return c


async def update_category(session: AsyncSession, c: Category, body: CategoryUpdate) -> Category:
    data = body.model_dump(exclude_unset=True)
    if "parent_id" in data:
        await _check_parent(session, c.id, data["parent_id"])
    if data.get("slug"):
        data["slug"] = await _slug_or_conflict(session, Category, data["slug"], c.id)
    for k, v in data.items():
        setattr(c, k, v)
    c.updated_at = utcnow()
    await session.flush()
    return c


async def delete_category(session: AsyncSession, c: Category) -> None:
    if (await session.exec(select(Category.id).where(Category.parent_id == c.id))).first():
        raise AppError("CATEGORY_HAS_CHILDREN", "Hapus atau pindahkan sub-kategorinya dulu.", 409)
    if (await session.exec(select(Product.id).where(Product.category_id == c.id))).first():
        raise AppError("CATEGORY_IN_USE", "Masih ada produk di kategori ini.", 409)
    await session.delete(c)
    await session.flush()


# ---------------------------------------------------------------- products


async def get_product(session: AsyncSession, product_id: uuid.UUID) -> Product:
    p = await session.get(Product, product_id)
    if p is None or p.deleted_at is not None:
        raise AppError("NOT_FOUND", "Produk tidak ditemukan.", 404)
    return p


async def _variants(session: AsyncSession, product_id: uuid.UUID) -> list[ProductVariant]:
    return list(
        (
            await session.exec(
                select(ProductVariant)
                .where(
                    ProductVariant.product_id == product_id,
                    col(ProductVariant.deleted_at).is_(None),
                )
                .order_by(col(ProductVariant.position), col(ProductVariant.created_at))
            )
        ).all()
    )


def variant_read(v: ProductVariant) -> VariantRead:
    return VariantRead.model_validate(v).model_copy(update={"is_low_stock": _is_low(v)})


async def product_images(
    session: AsyncSession, product_id: uuid.UUID, storage: ObjectStorage | None
) -> list[ProductImageRead]:
    rows = (
        await session.exec(
            select(ProductImage, Media)
            .join(Media, col(Media.id) == col(ProductImage.media_id))
            .where(ProductImage.product_id == product_id)
            .order_by(col(ProductImage.position))
        )
    ).all()
    out: list[ProductImageRead] = []
    for img, m in rows:
        read = media_read(m, storage) if storage else None
        out.append(
            ProductImageRead(
                media_id=m.id,
                position=img.position,
                alt=img.alt or m.alt,
                urls=read.urls if read else {},
                src=read.src if read else "",
            )
        )
    return out


async def set_images(session: AsyncSession, p: Product, images: list[ProductImageIn]) -> None:
    ids = [i.media_id for i in images]
    if len(set(ids)) != len(ids):
        raise AppError("DUPLICATE_IMAGE", "Ada gambar yang ganda.", 422)
    await require_media(session, ids, "product")
    await session.exec(delete(ProductImage).where(col(ProductImage.product_id) == p.id))
    for position, img in enumerate(images):
        session.add(
            ProductImage(product_id=p.id, media_id=img.media_id, position=position, alt=img.alt)
        )
    p.updated_at = utcnow()
    await session.flush()


async def product_read(
    session: AsyncSession, p: Product, storage: ObjectStorage | None = None
) -> ProductRead:
    category = await session.get(Category, p.category_id) if p.category_id else None
    return ProductRead(
        id=p.id,
        name=p.name,
        slug=p.slug,
        description=p.description,
        short_description=p.short_description,
        brand=p.brand,
        category_id=p.category_id,
        category_name=category.name if category else None,
        pet_type=p.pet_type,  # pyright: ignore[reportArgumentType]
        tags=list(p.tags),
        seo_title=p.seo_title,
        meta_description=p.meta_description,
        is_active=p.is_active,
        warranty_months=p.warranty_months,
        variants=[variant_read(v) for v in await _variants(session, p.id)],
        images=await product_images(session, p.id, storage),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _product_snapshot(p: ProductRead) -> dict[str, object]:
    d = p.model_dump(mode="json", exclude={"variants", "created_at", "updated_at", "category_name"})
    d["variants"] = {
        v.sku: {"price": v.price, "compare_at_price": v.compare_at_price, "is_active": v.is_active}
        for v in p.variants
    }
    return d


async def snapshot(session: AsyncSession, p: Product) -> dict[str, object]:
    return _product_snapshot(await product_read(session, p))


async def list_products(
    session: AsyncSession,
    page: PageParams,
    *,
    q: str | None,
    category_id: uuid.UUID | None,
    pet_type: str | None,
    brand: str | None,
    is_active: bool | None,
    low_stock: bool | None,
    sort: ProductSort,
    limit: int | None = None,
) -> tuple[list[ProductListItem], int]:
    vt = sa.inspect(ProductVariant).local_table
    pt = sa.inspect(Product).local_table
    ct = sa.inspect(Category).local_table
    agg = (
        sa.select(
            vt.c.product_id.label("pid"),
            func.count().label("variant_count"),
            func.min(vt.c.price).label("min_price"),
            func.max(vt.c.price).label("max_price"),
            func.coalesce(func.sum(vt.c.stock), 0).label("total_stock"),
            func.count()
            .filter(and_(vt.c.is_active, vt.c.stock <= vt.c.low_stock_threshold))
            .label("low"),
        )
        .where(vt.c.deleted_at.is_(None))
        .group_by(vt.c.product_id)
        .subquery()
    )
    stmt = (
        sa.select(pt, ct.c.name.label("category_name"), agg)
        .select_from(pt)
        .join(agg, agg.c.pid == pt.c.id, isouter=True)
        .join(ct, ct.c.id == pt.c.category_id, isouter=True)
        .where(pt.c.deleted_at.is_(None))
    )
    if q:
        like = like_pattern(q)
        sku_hit = (
            sa.select(vt.c.id)
            .where(
                vt.c.product_id == pt.c.id,
                vt.c.deleted_at.is_(None),
                vt.c.sku.ilike(like, escape="\\"),
            )
            .exists()
        )
        stmt = stmt.where(
            or_(
                pt.c.name.ilike(like, escape="\\"),
                pt.c.brand.ilike(like, escape="\\"),
                pt.c.tags.contains([q.strip().lower()]),  # @>, uses the GIN index
                sku_hit,
            )
        )
    if category_id:
        children = sa.select(ct.c.id).where(ct.c.parent_id == category_id)
        stmt = stmt.where(or_(pt.c.category_id == category_id, pt.c.category_id.in_(children)))
    if pet_type:
        stmt = stmt.where(
            pt.c.pet_type.in_([pet_type, "both"]) if pet_type != "both" else pt.c.pet_type == "both"
        )
    if brand:
        stmt = stmt.where(func.lower(pt.c.brand) == brand.lower())
    if is_active is not None:
        stmt = stmt.where(pt.c.is_active == is_active)
    if low_stock:
        stmt = stmt.where(agg.c.low > 0)

    sorts = {
        "newest": [pt.c.created_at.desc()],
        "oldest": [pt.c.created_at.asc()],
        "name": [func.lower(pt.c.name).asc()],
        "price_asc": [agg.c.min_price.asc().nulls_last()],
        "price_desc": [agg.c.max_price.desc().nulls_last()],
        "stock_asc": [agg.c.total_stock.asc().nulls_first()],
    }
    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(stmt.subquery())))
    ordered = stmt.order_by(*sorts[sort], pt.c.id)
    ordered = ordered.limit(limit) if limit else ordered.offset(page.offset).limit(page.page_size)
    rows = await fetch_rows(session, ordered)
    items = [
        ProductListItem(
            id=r.id,
            name=r.name,
            slug=r.slug,
            brand=r.brand,
            category_name=r.category_name,
            pet_type=r.pet_type,
            is_active=r.is_active,
            variant_count=r.variant_count or 0,
            min_price=r.min_price,
            max_price=r.max_price,
            total_stock=int(r.total_stock or 0),
            low_stock_variants=r.low or 0,
            created_at=r.created_at,
        )
        for r in rows
    ]
    return items, total


async def _check_category(session: AsyncSession, category_id: uuid.UUID | None) -> None:
    if category_id is not None:
        await get_category(session, category_id)


async def _add_variants(
    session: AsyncSession, product: Product, variants: list[VariantCreate], user_id: uuid.UUID
) -> None:
    await _sku_free(session, [v.sku for v in variants])
    created: list[ProductVariant] = []
    for i, body in enumerate(variants):
        data = body.model_dump(exclude={"stock"})
        data["position"] = body.position or i
        row = ProductVariant(**data, product_id=product.id, stock=0)
        session.add(row)
        created.append(row)
    await session.flush()
    opening = [
        StockChange(row.id, body.stock)
        for row, body in zip(created, variants, strict=True)
        if body.stock
    ]
    if opening:
        await stock_service.apply(session, opening, "restock", user_id=user_id, note="Stok awal")


async def create_product(session: AsyncSession, body: ProductCreate, user_id: uuid.UUID) -> Product:
    await _check_category(session, body.category_id)
    await retention.check_warranty(session, body.warranty_months)
    slug = (
        await _slug_or_conflict(session, Product, body.slug, None)
        if body.slug
        else await _unique_slug(session, Product, body.name, None)
    )
    p = Product(**body.model_dump(exclude={"slug", "variants"}), slug=slug)
    session.add(p)
    await session.flush()
    await _add_variants(session, p, body.variants, user_id)
    return p


async def update_product(session: AsyncSession, p: Product, body: ProductUpdate) -> Product:
    data = body.model_dump(exclude_unset=True, exclude={"clear_category"})
    if body.clear_category:
        data["category_id"] = None
    elif "category_id" in data:
        await _check_category(session, data["category_id"])
    if data.get("slug"):
        data["slug"] = await _slug_or_conflict(session, Product, data["slug"], p.id)
    if "warranty_months" in data and data["warranty_months"] is None:
        del data["warranty_months"]
    if data.get("warranty_months"):
        await retention.check_warranty(session, data["warranty_months"])
    if data.get("is_active") and not [v for v in await _variants(session, p.id) if v.is_active]:
        raise AppError("NO_ACTIVE_VARIANT", "Produk aktif butuh minimal satu varian aktif.", 422)
    for k, v in data.items():
        setattr(p, k, v)
    p.updated_at = utcnow()
    await session.flush()
    return p


async def delete_product(session: AsyncSession, p: Product) -> None:
    """Soft delete (coding_style.md): orders keep pointing at it."""
    now = utcnow()
    p.deleted_at, p.is_active, p.updated_at = now, False, now
    for v in await _variants(session, p.id):
        v.deleted_at, v.is_active = now, False
    await session.flush()


async def bulk_set_active(session: AsyncSession, ids: list[uuid.UUID], active: bool) -> int:
    rows = (
        await session.exec(
            select(Product).where(col(Product.id).in_(ids), col(Product.deleted_at).is_(None))
        )
    ).all()
    if active:
        with_variant = set(
            (
                await session.exec(
                    select(ProductVariant.product_id).where(
                        col(ProductVariant.product_id).in_([r.id for r in rows]),
                        col(ProductVariant.is_active),
                        col(ProductVariant.deleted_at).is_(None),
                    )
                )
            ).all()
        )
        missing = [str(r.id) for r in rows if r.id not in with_variant]
        if missing:
            raise AppError(
                "NO_ACTIVE_VARIANT",
                "Sebagian produk belum punya varian aktif.",
                422,
                {"products": missing},
            )
    for r in rows:
        r.is_active, r.updated_at = active, utcnow()
    await session.flush()
    return len(rows)


async def duplicate_product(session: AsyncSession, p: Product) -> Product:
    """A draft copy. SKUs get a `-COPY` suffix; stock starts at 0."""
    copy = Product(
        **p.model_dump(
            exclude={"id", "slug", "created_at", "updated_at", "deleted_at", "is_active"}
        ),
        slug=await _unique_slug(session, Product, f"{p.slug}-salinan", None),
        is_active=False,
    )
    copy.name = f"{p.name} (Salinan)"[:160]
    session.add(copy)
    await session.flush()
    images = (await session.exec(select(ProductImage).where(ProductImage.product_id == p.id))).all()
    for img in images:
        session.add(
            ProductImage(
                product_id=copy.id, media_id=img.media_id, position=img.position, alt=img.alt
            )
        )
    for v in await _variants(session, p.id):
        sku = f"{v.sku}-COPY"[:64]
        n = 1
        while (
            await session.exec(select(ProductVariant.id).where(ProductVariant.sku == sku))
        ).first():
            n += 1
            sku = f"{v.sku}-COPY{n}"[:64]
        session.add(
            ProductVariant(
                **v.model_dump(
                    exclude={
                        "id",
                        "product_id",
                        "sku",
                        "stock",
                        "created_at",
                        "updated_at",
                        "deleted_at",
                    }
                ),
                product_id=copy.id,
                sku=sku,
                stock=0,
            )
        )
    await session.flush()
    return copy


# ---------------------------------------------------------------- variants


async def get_variant(session: AsyncSession, variant_id: uuid.UUID) -> ProductVariant:
    v = await session.get(ProductVariant, variant_id)
    if v is None or v.deleted_at is not None:
        raise AppError("NOT_FOUND", "Varian tidak ditemukan.", 404)
    return v


async def add_variant(
    session: AsyncSession, p: Product, body: VariantCreate, user_id: uuid.UUID
) -> ProductVariant:
    await _add_variants(session, p, [body], user_id)
    row = (await session.exec(select(ProductVariant).where(ProductVariant.sku == body.sku))).one()
    return row


async def update_variant(
    session: AsyncSession, v: ProductVariant, body: VariantUpdate
) -> ProductVariant:
    data = body.model_dump(exclude_unset=True, exclude={"clear_compare_at_price", "clear_image"})
    if body.clear_compare_at_price:
        data["compare_at_price"] = None
    if body.clear_image:
        data["image_id"] = None
    elif data.get("image_id"):
        await require_media(session, [data["image_id"]], "product")
    if data.get("sku") and data["sku"] != v.sku:
        await _sku_free(session, [data["sku"]], except_id=v.id)
    price = data.get("price", v.price)
    compare = data.get("compare_at_price", v.compare_at_price)
    if compare is not None and compare <= price:
        raise AppError(
            "INVALID_COMPARE_AT_PRICE", "Harga coret harus lebih tinggi dari harga.", 422
        )
    if data.get("is_active") is False:
        await _keep_one_active(session, v)
    for k, val in data.items():
        setattr(v, k, val)
    v.updated_at = utcnow()
    await session.flush()
    return v


async def _keep_one_active(session: AsyncSession, v: ProductVariant) -> None:
    product = await session.get(Product, v.product_id)
    others = [x for x in await _variants(session, v.product_id) if x.is_active and x.id != v.id]
    if product and product.is_active and not others:
        raise AppError(
            "LAST_ACTIVE_VARIANT", "Produk aktif harus punya minimal satu varian aktif.", 409
        )


async def delete_variant(session: AsyncSession, v: ProductVariant) -> None:
    remaining = [x for x in await _variants(session, v.product_id) if x.id != v.id]
    if not remaining:
        raise AppError("LAST_VARIANT", "Produk harus punya minimal satu varian.", 409)
    await _keep_one_active(session, v)
    v.deleted_at, v.is_active, v.updated_at = utcnow(), False, utcnow()
    await session.flush()


# ---------------------------------------------------------------- inventory


async def list_inventory(
    session: AsyncSession,
    page: PageParams,
    *,
    q: str | None,
    low_stock: bool | None,
    product_id: uuid.UUID | None,
    product_ids: list[uuid.UUID] | None = None,
    limit: int | None = None,
) -> tuple[list[InventoryItem], int]:
    vt = sa.inspect(ProductVariant).local_table
    pt = sa.inspect(Product).local_table
    stmt = (
        sa.select(vt, pt.c.name.label("product_name"))
        .join(pt, pt.c.id == vt.c.product_id)
        .where(vt.c.deleted_at.is_(None), pt.c.deleted_at.is_(None))
    )
    if q:
        like = like_pattern(q)
        stmt = stmt.where(
            or_(
                vt.c.sku.ilike(like, escape="\\"),
                pt.c.name.ilike(like, escape="\\"),
                vt.c.name.ilike(like, escape="\\"),
            )
        )
    if low_stock:
        stmt = stmt.where(vt.c.is_active, vt.c.stock <= vt.c.low_stock_threshold)
    if product_id:
        stmt = stmt.where(vt.c.product_id == product_id)
    if product_ids is not None:
        stmt = stmt.where(vt.c.product_id.in_(product_ids))
    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(stmt.subquery())))
    ordered = stmt.order_by(vt.c.stock.asc(), func.lower(pt.c.name), vt.c.position, vt.c.id)
    ordered = ordered.limit(limit) if limit else ordered.offset(page.offset).limit(page.page_size)
    rows = await fetch_rows(session, ordered)
    return [
        InventoryItem(
            variant_id=r.id,
            product_id=r.product_id,
            product_name=r.product_name,
            variant_name=r.name,
            sku=r.sku,
            stock=r.stock,
            low_stock_threshold=r.low_stock_threshold,
            is_low_stock=bool(r.is_active and r.stock <= r.low_stock_threshold),
            is_active=r.is_active,
            updated_at=r.updated_at,
        )
        for r in rows
    ], total
