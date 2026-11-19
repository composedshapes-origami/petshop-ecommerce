"""Marketplace pricing (R23, A18): dated fee sets and recommended prices per variant.

Pricing is calculated, never pushed (D40): staff change the listings themselves.
HPP comes from `ProductVariant.cost_price`. Admin services only flush (D32).
"""

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows, fetch_scalar
from app.core.errors import AppError
from app.core.text import like_pattern
from app.models.base import utcnow
from app.models.catalog import Category, Product, ProductVariant
from app.models.marketplace import (
    PLATFORMS,
    MarketplaceFeeLine,
    MarketplaceFeeSet,
    MarketplaceListing,
)
from app.schemas.common import PageParams
from app.schemas.marketplace import (
    FeeLineRead,
    FeeSetIn,
    FeeSetRead,
    FeeSetSummary,
    PlatformPrice,
    PriceQuoteIn,
    PriceQuoteLine,
    PriceQuoteRead,
    PricingParams,
    VariantPricing,
)
from app.services.pricing_math import (
    BP,
    FeeLine,
    PercentBase,
    backward,
    forward,
    total_rate_bp,
)
from app.services.reports import today_wib

# ---------------------------------------------------------------- fee sets


@dataclass
class LoadedFeeSet:
    row: MarketplaceFeeSet
    lines: list[MarketplaceFeeLine]

    @property
    def fee_lines(self) -> list[FeeLine]:
        return [
            FeeLine(
                group=line.fee_group,  # pyright: ignore[reportArgumentType]
                label=line.label,
                fixed=line.fixed_amount,
                percent_bp=line.percent_bp,
                cap=line.cap,
            )
            for line in self.lines
        ]

    @property
    def base_rule(self) -> PercentBase:
        return self.row.percent_base  # pyright: ignore[reportReturnType]

    def summary(self) -> FeeSetSummary:
        r = self.row
        return FeeSetSummary(
            id=r.id,
            platform=r.platform,  # pyright: ignore[reportArgumentType]
            name=r.name,
            seller_program=r.seller_program,
            effective_from=r.effective_from,
        )


async def _load(session: AsyncSession, rows: list[MarketplaceFeeSet]) -> list[LoadedFeeSet]:
    if not rows:
        return []
    lines = (
        await session.exec(
            select(MarketplaceFeeLine)
            .where(col(MarketplaceFeeLine.fee_set_id).in_([r.id for r in rows]))
            .order_by(col(MarketplaceFeeLine.position), col(MarketplaceFeeLine.id))
        )
    ).all()
    by_set: dict[uuid.UUID, list[MarketplaceFeeLine]] = {r.id: [] for r in rows}
    for line in lines:
        by_set[line.fee_set_id].append(line)
    return [LoadedFeeSet(r, by_set[r.id]) for r in rows]


async def get_fee_set(session: AsyncSession, fee_set_id: uuid.UUID) -> LoadedFeeSet:
    row = await session.get(MarketplaceFeeSet, fee_set_id)
    if row is None:
        raise AppError("NOT_FOUND", "Tarif tidak ditemukan.", 404)
    return (await _load(session, [row]))[0]


async def fee_set_read(session: AsyncSession, fs: LoadedFeeSet) -> FeeSetRead:
    category = await session.get(Category, fs.row.category_id) if fs.row.category_id else None
    lines = fs.fee_lines
    return FeeSetRead(
        **fs.summary().model_dump(),
        category_id=fs.row.category_id,
        category_name=category.name if category else None,
        percent_base=fs.base_rule,
        rounding_step=fs.row.rounding_step,
        notes=fs.row.notes,
        lines=[FeeLineRead.model_validate(line) for line in fs.lines],
        total_rate_bp=total_rate_bp(lines),
        fixed_total=sum(line.fixed for line in lines),
        created_at=fs.row.created_at,
        updated_at=fs.row.updated_at,
    )


async def list_fee_sets(
    session: AsyncSession, page: PageParams, platform: str | None
) -> tuple[list[FeeSetRead], int]:
    stmt = select(MarketplaceFeeSet)
    if platform:
        stmt = stmt.where(MarketplaceFeeSet.platform == platform)
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    rows = (
        await session.exec(
            stmt.order_by(
                col(MarketplaceFeeSet.platform),
                col(MarketplaceFeeSet.effective_from).desc(),
                col(MarketplaceFeeSet.name),
            )
            .offset(page.offset)
            .limit(page.page_size)
        )
    ).all()
    return [await fee_set_read(session, fs) for fs in await _load(session, list(rows))], total


def _check_lines(body: FeeSetIn) -> None:
    r = sum(line.percent_bp for line in body.lines)
    if r >= BP:
        raise AppError(
            "RATE_TOO_HIGH",
            f"Total potongan persentase {r / 100:.2f}% harus di bawah 100%.",
            422,
            {"rate_bp": r, "field": "lines"},
        )


async def _write_lines(session: AsyncSession, fee_set_id: uuid.UUID, body: FeeSetIn) -> None:
    for i, line in enumerate(body.lines):
        session.add(MarketplaceFeeLine(fee_set_id=fee_set_id, position=i, **line.model_dump()))


async def _check_category(session: AsyncSession, category_id: uuid.UUID | None) -> None:
    if category_id is not None and await session.get(Category, category_id) is None:
        raise AppError("NOT_FOUND", "Kategori tidak ditemukan.", 404, {"field": "category_id"})


async def create_fee_set(session: AsyncSession, body: FeeSetIn) -> LoadedFeeSet:
    _check_lines(body)
    await _check_category(session, body.category_id)
    row = MarketplaceFeeSet(**body.model_dump(exclude={"lines"}))
    session.add(row)
    await session.flush()
    await _write_lines(session, row.id, body)
    await session.flush()
    return await get_fee_set(session, row.id)


async def update_fee_set(session: AsyncSession, fs: LoadedFeeSet, body: FeeSetIn) -> LoadedFeeSet:
    """Replaces the lines. For a new rate, staff should add a new dated set instead."""
    _check_lines(body)
    await _check_category(session, body.category_id)
    for k, v in body.model_dump(exclude={"lines"}).items():
        setattr(fs.row, k, v)
    fs.row.updated_at = utcnow()
    for line in fs.lines:
        await session.delete(line)
    await session.flush()
    await _write_lines(session, fs.row.id, body)
    await session.flush()
    return await get_fee_set(session, fs.row.id)


async def delete_fee_set(session: AsyncSession, fs: LoadedFeeSet) -> None:
    await session.delete(fs.row)
    await session.flush()


def fee_set_snapshot(fs: FeeSetRead) -> dict[str, Any]:
    return fs.model_dump(
        mode="json", exclude={"created_at", "updated_at", "category_name", "id"}
    ) | {"lines": [line.model_dump(mode="json", exclude={"id"}) for line in fs.lines]}


# ---------------------------------------------------------------- one calculation


def _margin_bp(profit: int | None, price: int) -> int | None:
    if profit is None or price <= 0:
        return None
    return round(profit * BP / price)


def quote(fs: LoadedFeeSet, body: PriceQuoteIn) -> PriceQuoteRead:
    lines = fs.fee_lines
    price = body.price
    if price is None:
        price = backward(
            body.target_payout or 0,
            lines,
            seller_voucher=body.seller_voucher,
            adjustment=body.adjustment,
            base_rule=fs.base_rule,
            rounding_step=fs.row.rounding_step,
        )
    b = forward(
        price,
        lines,
        seller_voucher=body.seller_voucher,
        adjustment=body.adjustment,
        base_rule=fs.base_rule,
    )
    profit = b.final_payout - body.hpp - body.own_costs if body.hpp is not None else None
    return PriceQuoteRead(
        fee_set=fs.summary(),
        percent_base=fs.base_rule,
        rounding_step=fs.row.rounding_step,
        total_rate_bp=total_rate_bp(lines),
        price=b.price,
        seller_voucher=b.seller_voucher,
        base=b.base,
        lines=[
            PriceQuoteLine(
                fee_group=a.line.group,
                label=a.line.label,
                fixed_amount=a.line.fixed,
                percent_bp=a.line.percent_bp,
                cap=a.line.cap,
                percent_amount=a.percent_amount,
                amount=a.amount,
            )
            for a in b.lines
        ],
        fees_total=b.fees_total,
        estimated_payout=b.estimated_payout,
        adjustment=b.adjustment,
        final_payout=b.final_payout,
        hpp=body.hpp,
        own_costs=body.own_costs,
        profit=profit,
        margin_bp=_margin_bp(profit, b.price),
    )


# ---------------------------------------------------------------- per-variant table


def pick_fee_set(
    sets: list[LoadedFeeSet],
    platform: str,
    category_id: uuid.UUID | None,
    parent_id: uuid.UUID | None,
    as_of: date,
) -> LoadedFeeSet | None:
    """The set for this platform and date: own category > parent category > all categories,
    then the latest `effective_from`, then the newest."""

    def rank(fs: LoadedFeeSet) -> int | None:
        c = fs.row.category_id
        if c is None:
            return 0
        if category_id is not None and c == category_id:
            return 2
        if parent_id is not None and c == parent_id:
            return 1
        return None

    best: tuple[int, date, object, LoadedFeeSet] | None = None
    for fs in sets:
        if fs.row.platform != platform or fs.row.effective_from > as_of:
            continue
        r = rank(fs)
        if r is None:
            continue
        key = (r, fs.row.effective_from, fs.row.created_at, fs)
        if best is None or key[:3] > best[:3]:  # pyright: ignore[reportOperatorIssue]
            best = key
    return best[3] if best else None


def target_payout(hpp: int, p: PricingParams) -> int:
    profit = p.profit_value if p.profit_mode == "amount" else (hpp * p.profit_value + BP // 2) // BP
    return hpp + p.own_costs + profit


def price_for(
    fs: LoadedFeeSet | None,
    platform: str,
    hpp: int | None,
    listed: int | None,
    p: PricingParams,
) -> PlatformPrice:
    empty = PlatformPrice(
        platform=platform,  # pyright: ignore[reportArgumentType]
        fee_set=fs.summary() if fs else None,
        recommended_price=None,
        estimated_payout=None,
        final_payout=None,
        profit=None,
        margin_bp=None,
        listed_price=listed,
        below_recommendation=False,
    )
    if hpp is None:
        return empty.model_copy(update={"error": "NO_COST_PRICE"})
    if fs is None:
        return empty.model_copy(update={"error": "NO_FEE_SET"})
    try:
        q = quote(
            fs,
            PriceQuoteIn(
                fee_set_id=fs.row.id,
                target_payout=target_payout(hpp, p),
                seller_voucher=p.seller_voucher,
                adjustment=p.adjustment,
                hpp=hpp,
                own_costs=p.own_costs,
            ),
        )
    except AppError as exc:
        if exc.code != "RATE_TOO_HIGH":
            raise
        return empty.model_copy(update={"error": "RATE_TOO_HIGH"})
    return empty.model_copy(
        update={
            "recommended_price": q.price,
            "estimated_payout": q.estimated_payout,
            "final_payout": q.final_payout,
            "profit": q.profit,
            "margin_bp": q.margin_bp,
            "below_recommendation": listed is not None and listed < q.price,
        }
    )


async def list_pricing(
    session: AsyncSession, p: PricingParams, *, limit: int | None = None
) -> tuple[list[VariantPricing], int]:
    vt = sa.inspect(ProductVariant).local_table
    pt = sa.inspect(Product).local_table
    ct = sa.inspect(Category).local_table
    stmt = (
        sa.select(
            vt.c.id,
            vt.c.product_id,
            vt.c.name,
            vt.c.sku,
            vt.c.price,
            vt.c.cost_price,
            pt.c.name.label("product_name"),
            pt.c.category_id,
            ct.c.name.label("category_name"),
            ct.c.parent_id.label("category_parent_id"),
        )
        .join(pt, pt.c.id == vt.c.product_id)
        .join(ct, ct.c.id == pt.c.category_id, isouter=True)
        .where(vt.c.deleted_at.is_(None), pt.c.deleted_at.is_(None))
    )
    if p.q:
        like = like_pattern(p.q)
        stmt = stmt.where(
            or_(
                vt.c.sku.ilike(like, escape="\\"),
                pt.c.name.ilike(like, escape="\\"),
                vt.c.name.ilike(like, escape="\\"),
            )
        )
    total = int(await fetch_scalar(session, sa.select(func.count()).select_from(stmt.subquery())))
    ordered = stmt.order_by(func.lower(pt.c.name), vt.c.position, vt.c.id)
    ordered = ordered.limit(limit) if limit else ordered.offset(p.offset).limit(p.page_size)
    rows = await fetch_rows(session, ordered)

    platforms = [p.platform] if p.platform else list(PLATFORMS)
    sets = await _load(
        session,
        list(
            (
                await session.exec(
                    select(MarketplaceFeeSet).where(col(MarketplaceFeeSet.platform).in_(platforms))
                )
            ).all()
        ),
    )
    listings = (
        await session.exec(
            select(MarketplaceListing).where(
                col(MarketplaceListing.variant_id).in_([r.id for r in rows])
            )
        )
    ).all()
    listed = {(row.variant_id, row.platform): row.listed_price for row in listings}
    as_of = p.as_of or today_wib()
    items: list[VariantPricing] = []
    for r in rows:
        hpp: int | None = r.cost_price
        items.append(
            VariantPricing(
                variant_id=r.id,
                product_id=r.product_id,
                product_name=r.product_name,
                variant_name=r.name,
                sku=r.sku,
                category_name=r.category_name,
                shop_price=r.price,
                hpp=hpp,
                target_payout=target_payout(hpp, p) if hpp is not None else None,
                platforms=[
                    price_for(
                        pick_fee_set(sets, pl, r.category_id, r.category_parent_id, as_of),
                        pl,
                        hpp,
                        listed.get((r.id, pl)),
                        p,
                    )
                    for pl in platforms
                ],
            )
        )
    return items, total


async def set_listed_price(
    session: AsyncSession, variant_id: uuid.UUID, platform: str, listed_price: int | None
) -> tuple[int | None, int | None]:
    """Returns (before, after)."""
    variant = await session.get(ProductVariant, variant_id)
    if variant is None or variant.deleted_at is not None:
        raise AppError("NOT_FOUND", "Varian tidak ditemukan.", 404)
    row = (
        await session.exec(
            select(MarketplaceListing).where(
                MarketplaceListing.variant_id == variant_id,
                MarketplaceListing.platform == platform,
            )
        )
    ).first()
    if row is None:
        row = MarketplaceListing(variant_id=variant_id, platform=platform)
        session.add(row)
    before = row.listed_price
    row.listed_price, row.updated_at = listed_price, utcnow()
    await session.flush()
    return before, listed_price
