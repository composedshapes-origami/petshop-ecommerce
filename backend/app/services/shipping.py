"""Coverage areas and shipping rates (R13, R16, D10).

Provider answers are cached in `shipping_cache`: areas for a week, rates for
SHIPPING_RATE_CACHE_HOURS (6) per origin, destination and weight bucket.
The cache commits on its own, so a slow provider call is never repeated
because a later step of the same request failed.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from datetime import timedelta
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.shipping import Area, RateQuote, ShippingProvider
from app.models.base import utcnow
from app.models.orders import ShippingTier
from app.models.shipping import ShippingCache
from app.schemas.cart import (
    ShippingChoice,
    ShippingOptionsRead,
    ShippingService,
    ShippingTierOption,
)
from app.schemas.content import StoreSettingsData
from app.services.content import get_settings_row

log = logging.getLogger(__name__)

AREA_TTL = timedelta(days=7)
TIERS: tuple[ShippingTier, ...] = ("sameday", "nextday", "regular", "cargo")


async def _cached[T](
    session: AsyncSession,
    key: str,
    ttl: timedelta,
    fetch: Callable[[], Awaitable[T]],
    dump: Callable[[T], Any],
    load: Callable[[Any], T],
) -> T:
    now = utcnow()
    row = await session.get(ShippingCache, key)
    if row is not None and row.expires_at > now:
        return load(row.data)
    value = await fetch()
    stmt = insert(ShippingCache).values(key=key, data=dump(value), expires_at=now + ttl)
    stmt = stmt.on_conflict_do_update(
        index_elements=["key"],
        set_={"data": stmt.excluded.data, "expires_at": stmt.excluded.expires_at},
    )
    await session.exec(stmt)  # pyright: ignore[reportCallIssue, reportArgumentType]
    # Housekeeping: drop a few stale entries now and then, never a big delete.
    await session.exec(
        delete(ShippingCache).where(
            col(ShippingCache.key).in_(
                select(ShippingCache.key)
                .where(col(ShippingCache.expires_at) < now - timedelta(days=1))
                .limit(50)
            )
        )
    )
    await session.commit()
    return value


def _areas_dump(areas: list[Area]) -> list[dict[str, Any]]:
    return [asdict(a) for a in areas]


def _areas_load(data: Any) -> list[Area]:
    return [Area(**a) for a in data]


async def provinces(session: AsyncSession, provider: ShippingProvider) -> list[Area]:
    return await _cached(
        session,
        f"areas:{provider.name}:provinces",
        AREA_TTL,
        provider.provinces,
        _areas_dump,
        _areas_load,
    )


async def cities(session: AsyncSession, provider: ShippingProvider, province_id: str) -> list[Area]:
    return await _cached(
        session,
        f"areas:{provider.name}:cities:{province_id}",
        AREA_TTL,
        lambda: provider.cities(province_id),
        _areas_dump,
        _areas_load,
    )


async def districts(session: AsyncSession, provider: ShippingProvider, city_id: str) -> list[Area]:
    return await _cached(
        session,
        f"areas:{provider.name}:districts:{city_id}",
        AREA_TTL,
        lambda: provider.districts(city_id),
        _areas_dump,
        _areas_load,
    )


async def resolve_area(
    session: AsyncSession,
    provider: ShippingProvider,
    province_id: str,
    city_id: str,
    district_id: str,
) -> tuple[Area, Area, Area]:
    """Checks the three IDs belong together and returns the provider's own names."""

    def pick(areas: list[Area], area_id: str, field: str) -> Area:
        for a in areas:
            if a.id == area_id:
                return a
        raise AppError(
            "VALIDATION_ERROR",
            "Wilayah tidak ditemukan.",
            422,
            {"errors": [{"loc": ["body", field], "msg": "unknown area", "type": "value_error"}]},
        )

    province = pick(await provinces(session, provider), province_id, "province_id")
    city = pick(await cities(session, provider, province_id), city_id, "city_id")
    district = pick(await districts(session, provider, city_id), district_id, "district_id")
    return province, city, district


# ---------------------------------------------------------------- rates


def tier_of(quote: RateQuote) -> ShippingTier | None:
    """R16 mapping, from config: an override for `courier:SERVICE`, else the provider's group."""
    settings = get_settings()
    override = settings.shipping_tier_overrides.get(
        f"{quote.courier_code}:{quote.service_code}".lower()
    ) or settings.shipping_tier_overrides.get(f"{quote.courier_code}:{quote.service_code}")
    tier = override or settings.shipping_tier_groups.get(quote.group)
    return tier if tier in TIERS else None  # pyright: ignore[reportReturnType]


def weight_bucket(grams: int) -> int:
    step = get_settings().shipping_weight_bucket_grams
    return max(step, -(-grams // step) * step)


def group_tiers(
    quotes: list[RateQuote], weight_grams: int, cargo_min_grams: int
) -> list[ShippingTierOption]:
    """Quotes → tiers in R16 order. Empty tiers are hidden; cargo only from the threshold."""
    by_tier: dict[ShippingTier, list[ShippingService]] = {}
    for q in quotes:
        tier = tier_of(q)
        if tier is None or q.cost <= 0:
            continue
        if tier == "cargo" and weight_grams < cargo_min_grams:
            continue
        by_tier.setdefault(tier, []).append(
            ShippingService(
                courier_code=q.courier_code,
                service_code=q.service_code,
                service_name=q.service_name,
                cost=q.cost,
                etd=q.etd,
            )
        )
    return [
        ShippingTierOption(
            tier=t, services=sorted(by_tier[t], key=lambda s: (s.cost, s.service_name))
        )
        for t in TIERS
        if by_tier.get(t)
    ]


async def store_settings(session: AsyncSession) -> StoreSettingsData:
    return StoreSettingsData.model_validate((await get_settings_row(session)).data)


async def quotes(
    session: AsyncSession, provider: ShippingProvider, origin: str, destination: str, grams: int
) -> list[RateQuote]:
    bucket = weight_bucket(grams)
    hours = get_settings().shipping_rate_cache_hours
    return await _cached(
        session,
        f"rates:{provider.name}:{origin}:{destination}:{bucket}",
        timedelta(hours=hours),
        # Item value is left out so prices stay cacheable; we don't buy insurance.
        lambda: provider.rates(origin, destination, bucket, 0),
        lambda qs: [asdict(q) for q in qs],
        lambda data: [RateQuote(**q) for q in data],
    )


async def options(
    session: AsyncSession, provider: ShippingProvider, destination: str, weight_grams: int
) -> ShippingOptionsRead:
    settings = await store_settings(session)
    origin = settings.origin.district_id
    if not origin:
        raise AppError(
            "SHIPPING_ORIGIN_MISSING",
            "Alamat asal pengiriman toko belum diatur. Hubungi kami.",
            503,
        )
    if weight_grams <= 0:
        return ShippingOptionsRead(weight_grams=0, tiers=[])
    found = await quotes(session, provider, origin, destination, weight_grams)
    return ShippingOptionsRead(
        weight_grams=weight_grams,
        tiers=group_tiers(found, weight_grams, settings.cargo_min_weight_grams),
    )


async def chosen(
    session: AsyncSession,
    provider: ShippingProvider,
    destination: str,
    weight_grams: int,
    choice: ShippingChoice,
) -> ShippingService:
    """The price for the customer's pick, from our own lookup, never from the browser."""
    for tier in (await options(session, provider, destination, weight_grams)).tiers:
        if tier.tier != choice.tier:
            continue
        for s in tier.services:
            if s.courier_code == choice.courier_code and s.service_code == choice.service_code:
                return s
    raise AppError(
        "SHIPPING_OPTION_UNAVAILABLE",
        "Pilihan pengiriman ini tidak tersedia lagi. Pilih ulang.",
        409,
    )
