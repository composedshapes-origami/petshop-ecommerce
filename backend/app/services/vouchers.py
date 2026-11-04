"""Voucher rules (R14) and admin CRUD (A7).

`evaluate()` is the single rule engine: checkout (M4) and the admin's usage
stats use it. It's pure, so every rule is unit-tested without a database.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import func
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows
from app.core.errors import AppError
from app.models.base import utcnow
from app.models.catalog import Category, Product
from app.models.vouchers import Voucher, VoucherCategory, VoucherProduct, VoucherRedemption
from app.schemas.common import PageParams
from app.schemas.vouchers import (
    VoucherCreate,
    VoucherRead,
    VoucherStats,
    VoucherStatus,
    VoucherUpdate,
)

# ---------------------------------------------------------------- rule engine


@dataclass(frozen=True)
class CartLine:
    product_id: uuid.UUID
    category_id: uuid.UUID | None
    line_total: int


@dataclass(frozen=True)
class VoucherContext:
    lines: list[CartLine]
    shipping_cost: int
    now: datetime
    customer_uses: int = 0
    customer_has_paid_order: bool = False


@dataclass
class VoucherRules:
    type: str
    value: int
    max_discount: int | None
    min_subtotal: int
    starts_at: datetime | None
    ends_at: datetime | None
    usage_limit: int | None
    per_customer_limit: int | None
    first_order_only: bool
    is_active: bool
    used_count: int
    product_ids: set[uuid.UUID] = field(default_factory=lambda: set())
    category_ids: set[uuid.UUID] = field(default_factory=lambda: set())


@dataclass(frozen=True)
class VoucherResult:
    ok: bool
    discount: int = 0
    shipping_discount: int = 0
    reason: str | None = None
    """Error code when not ok: VOUCHER_INACTIVE, VOUCHER_NOT_STARTED, …"""


def evaluate(rules: VoucherRules, ctx: VoucherContext) -> VoucherResult:
    def no(reason: str) -> VoucherResult:
        return VoucherResult(ok=False, reason=reason)

    if not rules.is_active:
        return no("VOUCHER_INACTIVE")
    if rules.starts_at and ctx.now < rules.starts_at:
        return no("VOUCHER_NOT_STARTED")
    if rules.ends_at and ctx.now >= rules.ends_at:
        return no("VOUCHER_EXPIRED")
    if rules.usage_limit is not None and rules.used_count >= rules.usage_limit:
        return no("VOUCHER_USED_UP")
    if rules.per_customer_limit is not None and ctx.customer_uses >= rules.per_customer_limit:
        return no("VOUCHER_LIMIT_REACHED")
    if rules.first_order_only and ctx.customer_has_paid_order:
        return no("VOUCHER_FIRST_ORDER_ONLY")

    subtotal = sum(line.line_total for line in ctx.lines)
    if subtotal < rules.min_subtotal:
        return no("VOUCHER_MIN_SUBTOTAL")
    scoped = bool(rules.product_ids or rules.category_ids)
    eligible = sum(
        line.line_total
        for line in ctx.lines
        if not scoped
        or line.product_id in rules.product_ids
        or (line.category_id is not None and line.category_id in rules.category_ids)
    )
    if eligible == 0:
        return no("VOUCHER_NOT_APPLICABLE")

    if rules.type == "free_shipping":
        cut = min(ctx.shipping_cost, rules.max_discount or 0)
        return VoucherResult(ok=True, shipping_discount=cut)
    if rules.type == "percentage":
        cut = eligible * rules.value // 100  # floor: never give away a fraction of a rupiah
        if rules.max_discount is not None:
            cut = min(cut, rules.max_discount)
        return VoucherResult(ok=True, discount=min(cut, eligible))
    return VoucherResult(ok=True, discount=min(rules.value, eligible))


def status_of(v: Voucher, now: datetime) -> VoucherStatus:
    if not v.is_active:
        return "inactive"
    if v.ends_at and now >= v.ends_at:
        return "expired"
    if v.usage_limit is not None and v.used_count >= v.usage_limit:
        return "used_up"
    if v.starts_at and now < v.starts_at:
        return "scheduled"
    return "active"


# ---------------------------------------------------------------- admin CRUD


async def _scope(
    session: AsyncSession, voucher_id: uuid.UUID
) -> tuple[list[uuid.UUID], list[uuid.UUID]]:
    products = (
        await session.exec(
            select(VoucherProduct.product_id).where(VoucherProduct.voucher_id == voucher_id)
        )
    ).all()
    categories = (
        await session.exec(
            select(VoucherCategory.category_id).where(VoucherCategory.voucher_id == voucher_id)
        )
    ).all()
    return sorted(products), sorted(categories)


async def rules_of(session: AsyncSession, v: Voucher) -> VoucherRules:
    products, categories = await _scope(session, v.id)
    return VoucherRules(
        **{
            k: getattr(v, k)
            for k in VoucherRules.__dataclass_fields__
            if k not in ("product_ids", "category_ids")
        },
        product_ids=set(products),
        category_ids=set(categories),
    )


async def voucher_read(session: AsyncSession, v: Voucher) -> VoucherRead:
    products, categories = await _scope(session, v.id)
    return VoucherRead(
        **v.model_dump(exclude={"type"}),
        type=v.type,  # pyright: ignore[reportArgumentType]
        status=status_of(v, utcnow()),
        product_ids=products,
        category_ids=categories,
    )


async def snapshot(session: AsyncSession, v: Voucher) -> dict[str, object]:
    return (await voucher_read(session, v)).model_dump(
        mode="json", exclude={"id", "status", "used_count", "created_at", "updated_at"}
    )


async def get_voucher(session: AsyncSession, voucher_id: uuid.UUID) -> Voucher:
    v = await session.get(Voucher, voucher_id)
    if v is None:
        raise AppError("NOT_FOUND", "Voucher tidak ditemukan.", 404)
    return v


async def _check_code(session: AsyncSession, code: str, except_id: uuid.UUID | None) -> None:
    stmt = select(Voucher.id).where(Voucher.code == code)
    if except_id:
        stmt = stmt.where(Voucher.id != except_id)
    if (await session.exec(stmt)).first():
        raise AppError("CODE_TAKEN", "Kode voucher sudah dipakai.", 409)


async def _set_scope(
    session: AsyncSession, v: Voucher, products: list[uuid.UUID], categories: list[uuid.UUID]
) -> None:
    if products:
        found = (await session.exec(select(Product.id).where(col(Product.id).in_(products)))).all()
        if len(found) != len(set(products)):
            raise AppError("NOT_FOUND", "Sebagian produk tidak ditemukan.", 404)
    if categories:
        found = (
            await session.exec(select(Category.id).where(col(Category.id).in_(categories)))
        ).all()
        if len(found) != len(set(categories)):
            raise AppError("NOT_FOUND", "Sebagian kategori tidak ditemukan.", 404)
    await session.exec(delete(VoucherProduct).where(col(VoucherProduct.voucher_id) == v.id))
    await session.exec(delete(VoucherCategory).where(col(VoucherCategory.voucher_id) == v.id))
    for pid in sorted(set(products)):
        session.add(VoucherProduct(voucher_id=v.id, product_id=pid))
    for cid in sorted(set(categories)):
        session.add(VoucherCategory(voucher_id=v.id, category_id=cid))


async def create_voucher(session: AsyncSession, body: VoucherCreate) -> Voucher:
    await _check_code(session, body.code, None)
    v = Voucher(**body.model_dump(exclude={"product_ids", "category_ids"}))
    session.add(v)
    await session.flush()
    await _set_scope(session, v, body.product_ids, body.category_ids)
    await session.flush()
    return v


async def _uses(session: AsyncSession, voucher_id: uuid.UUID) -> int:
    return (
        await session.exec(
            select(func.count())
            .select_from(VoucherRedemption)
            .where(VoucherRedemption.voucher_id == voucher_id)
        )
    ).one()


async def update_voucher(session: AsyncSession, v: Voucher, body: VoucherUpdate) -> Voucher:
    if body.code != v.code:
        if await _uses(session, v.id):
            raise AppError(
                "VOUCHER_USED", "Kode voucher yang sudah dipakai tidak bisa diganti.", 409
            )
        await _check_code(session, body.code, v.id)
    if body.usage_limit is not None and body.usage_limit < v.used_count:
        raise AppError(
            "USAGE_LIMIT_TOO_LOW",
            "Batas pemakaian lebih kecil dari jumlah yang sudah terpakai.",
            422,
        )
    for k, val in body.model_dump(exclude={"product_ids", "category_ids"}).items():
        setattr(v, k, val)
    v.updated_at = utcnow()
    await _set_scope(session, v, body.product_ids, body.category_ids)
    await session.flush()
    return v


async def set_active(session: AsyncSession, v: Voucher, active: bool) -> Voucher:
    v.is_active, v.updated_at = active, utcnow()
    await session.flush()
    return v


async def delete_voucher(session: AsyncSession, v: Voucher) -> None:
    if await _uses(session, v.id):
        raise AppError(
            "VOUCHER_USED", "Voucher yang sudah dipakai tidak bisa dihapus. Nonaktifkan saja.", 409
        )
    await session.delete(v)
    await session.flush()


async def list_vouchers(
    session: AsyncSession, page: PageParams, *, q: str | None, status: VoucherStatus | None
) -> tuple[list[VoucherRead], int]:
    stmt = select(Voucher)
    if q:
        from app.core.text import like_pattern

        like = like_pattern(q)
        stmt = stmt.where(
            (col(Voucher.code).ilike(like, escape="\\"))
            | (col(Voucher.name).ilike(like, escape="\\"))
        )
    now = utcnow()
    if status == "inactive":
        stmt = stmt.where(col(Voucher.is_active).is_(False))
    elif status == "expired":
        stmt = stmt.where(col(Voucher.is_active), col(Voucher.ends_at) <= now)
    elif status == "used_up":
        stmt = stmt.where(
            col(Voucher.is_active),
            col(Voucher.usage_limit).is_not(None),
            col(Voucher.used_count) >= col(Voucher.usage_limit),
        )
    elif status == "scheduled":
        stmt = stmt.where(col(Voucher.is_active), col(Voucher.starts_at) > now)
    elif status == "active":
        stmt = stmt.where(
            col(Voucher.is_active),
            (col(Voucher.starts_at).is_(None)) | (col(Voucher.starts_at) <= now),
            (col(Voucher.ends_at).is_(None)) | (col(Voucher.ends_at) > now),
            (col(Voucher.usage_limit).is_(None))
            | (col(Voucher.used_count) < col(Voucher.usage_limit)),
        )
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    rows = (
        await session.exec(
            stmt.order_by(col(Voucher.created_at).desc()).offset(page.offset).limit(page.page_size)
        )
    ).all()
    return [await voucher_read(session, v) for v in rows], total


async def stats(session: AsyncSession, v: Voucher) -> VoucherStats:
    rt = sa.inspect(VoucherRedemption).local_table
    live = rt.c.revoked_at.is_(None)
    [row] = await fetch_rows(
        session,
        sa.select(
            func.count().filter(live).label("uses"),
            func.count(func.distinct(rt.c.user_id)).filter(live).label("customers"),
            func.coalesce(func.sum(rt.c.discount_amount).filter(live), 0).label("total"),
            func.count().filter(rt.c.revoked_at.is_not(None)).label("revoked"),
            func.min(rt.c.created_at).label("first"),
            func.max(rt.c.created_at).label("last"),
        ).where(rt.c.voucher_id == v.id),
    )
    return VoucherStats(
        voucher_id=v.id,
        uses=row.uses,
        unique_customers=row.customers,
        total_discount=int(row.total),
        revoked=row.revoked,
        first_used_at=row.first,
        last_used_at=row.last,
    )
