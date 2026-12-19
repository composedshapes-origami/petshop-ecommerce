"""Marketplace channels and one stock balance (R24, A19, D9, D40).

- Platform orders come in through `MarketplaceChannel.orders()` and are stored in
  `marketplace_orders`. Each mapped line takes our stock through `services/stock.py`
  with a `marketplace_sale` movement (never by writing `stock`); a cancel or return
  gives it back. A line for a platform SKU nobody mapped yet waits, and mapping it
  takes the stock then.
- After the imports, our balance is pushed to every mapped platform SKU whose listed
  stock differs (so shop sales reach the platforms too).
- Replenishment: average daily sales across all channels over a window (28 days by
  default) give the date stock reaches the minimum, and the reorder date is that
  minus the supplier lead time.

Admin services only flush (D32). `sync_all` is also used by the worker and the jobs
endpoint, which commit per platform.
"""

import hashlib
import logging
import re
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy import func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings as get_app_settings
from app.core.crypto import seal, unseal
from app.core.db import fetch_rows
from app.core.errors import AppError
from app.core.text import like_pattern
from app.integrations.marketplaces import (
    CONNECTOR_NOTES,
    ChannelOrder,
    ChannelTokens,
    MarketplaceChannel,
    MarketplaceTokenError,
    StockTarget,
    connect_mode,
    connector_configured,
)
from app.models.base import utcnow
from app.models.catalog import Product, ProductVariant
from app.models.marketplace import (
    PLATFORM_LABELS,
    PLATFORMS,
    MarketplaceConnection,
    MarketplaceListing,
    MarketplaceOrder,
    MarketplaceOrderItem,
    MarketplaceSettings,
)
from app.schemas.catalog import ProductCreate, VariantCreate
from app.schemas.marketplace import (
    ChannelRead,
    DailySales,
    DailySalesRow,
    ListingRead,
    MarketplaceOrderItemRead,
    MarketplaceOrderRead,
    PlatformStock,
    ReorderReminder,
    StockRow,
    SyncPlatformResult,
)
from app.services import catalog, push
from app.services import stock as stock_service
from app.services.reports import WIB, sales_by_variant, sales_daily, today_wib, wib_range
from app.services.stock import StockChange

log = logging.getLogger(__name__)

RETURNED = ("cancelled", "returned")
FIRST_SYNC_DAYS = 30
SYNC_OVERLAP = timedelta(minutes=10)
"""Ask a little further back than the last import, in case the platform is late to index."""


# ---------------------------------------------------------------- settings


async def get_settings_row(session: AsyncSession) -> MarketplaceSettings:
    row = await session.get(MarketplaceSettings, 1)
    if row is None:
        row = MarketplaceSettings(id=1)
        session.add(row)
        await session.flush()
    return row


# ---------------------------------------------------------------- connections


async def get_connection(session: AsyncSession, platform: str) -> MarketplaceConnection:
    row = (
        await session.exec(
            select(MarketplaceConnection).where(MarketplaceConnection.platform == platform)
        )
    ).first()
    if row is None:
        row = MarketplaceConnection(platform=platform)
        session.add(row)
        await session.flush()
    return row


async def list_channels(session: AsyncSession) -> list[ChannelRead]:
    conns = {c.platform: c for c in (await session.exec(select(MarketplaceConnection))).all()}
    lt = sa.inspect(MarketplaceListing).local_table
    vt = sa.inspect(ProductVariant).local_table
    counts = {
        r.platform: r
        for r in await fetch_rows(
            session,
            sa.select(
                lt.c.platform,
                func.count()
                .filter(lt.c.variant_id.is_not(None), lt.c.platform_sku.is_not(None))
                .label("mapped"),
                func.count().filter(lt.c.variant_id.is_(None)).label("unmapped"),
                func.count()
                .filter(
                    lt.c.variant_id.is_not(None),
                    lt.c.platform_sku.is_not(None),
                    lt.c.listed_stock.is_not(None),
                    lt.c.listed_stock != vt.c.stock,
                )
                .label("mismatched"),
            )
            .select_from(lt.outerjoin(vt, vt.c.id == lt.c.variant_id))
            .group_by(lt.c.platform),
        )
    }
    settings = get_app_settings()
    test_orders = settings.marketplace_channels == "fake" and not settings.is_production
    out: list[ChannelRead] = []
    for p in PLATFORMS:
        c, n = conns.get(p), counts.get(p)
        out.append(
            ChannelRead(
                platform=p,
                label=PLATFORM_LABELS[p],
                status=(c.status if c else "not_connected"),  # pyright: ignore[reportArgumentType]
                connector_available=connector_configured(p),
                connect_mode=connect_mode(p),
                connector_notes=CONNECTOR_NOTES[p],
                test_orders=test_orders,
                shop_name=c.shop_name if c else None,
                connected_at=c.connected_at if c else None,
                last_sync_at=c.last_sync_at if c else None,
                last_error=c.last_error if c else None,
                mapped_skus=int(n.mapped) if n else 0,
                unmapped_skus=int(n.unmapped) if n else 0,
                mismatched_skus=int(n.mismatched) if n else 0,
            )
        )
    return out


# ---------------------------------------------------------------- connecting (D44)

STATE_LIFETIME = timedelta(minutes=15)
REFRESH_MARGIN = timedelta(minutes=10)
ChannelFactory = Callable[[str, ChannelTokens | None], MarketplaceChannel]


def callback_url() -> str:
    """One URL for every platform, through the shop's own domain (the /api proxy, D34).
    Register it on each platform's app. The `state` says which platform is coming back."""
    return f"{get_app_settings().app_url.rstrip('/')}/api/v1/marketplace/callback"


def tokens_of(conn: MarketplaceConnection) -> ChannelTokens | None:
    if not conn.secrets_enc:
        return None
    return ChannelTokens(
        secrets=unseal(conn.secrets_enc),
        shop_id=conn.shop_id or "",
        shop_name=conn.shop_name or "",
        access_expires_at=conn.access_expires_at,
        refresh_expires_at=conn.refresh_expires_at,
        extra=dict(conn.extra or {}),
    )


def store_tokens(conn: MarketplaceConnection, tokens: ChannelTokens) -> None:
    conn.secrets_enc = seal(tokens.secrets)
    conn.shop_id = tokens.shop_id or conn.shop_id
    conn.shop_name = tokens.shop_name or conn.shop_name
    conn.access_expires_at = tokens.access_expires_at
    conn.refresh_expires_at = tokens.refresh_expires_at
    conn.extra = {**(conn.extra or {}), **tokens.extra}
    conn.updated_at = utcnow()


def _hash(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


async def start_connect(
    session: AsyncSession, platform: str, user_id: uuid.UUID, factory: ChannelFactory
) -> str | None:
    """OAuth platforms: the URL to send the SUPERADMIN to, with a single-use state.
    Credentials platforms (Blibli): None; the page asks for the keys instead."""
    channel = factory(platform, None)
    if channel.connect_mode == "credentials":
        return None
    state = secrets.token_urlsafe(32)
    conn = await get_connection(session, platform)
    conn.oauth_state_hash, conn.oauth_user_id = _hash(state), user_id
    conn.oauth_state_expires_at = utcnow() + STATE_LIFETIME
    await session.flush()
    return channel.authorize_url(state, callback_url())


def _connected(
    conn: MarketplaceConnection, tokens: ChannelTokens, user_id: uuid.UUID | None
) -> None:
    store_tokens(conn, tokens)
    conn.status, conn.connected_by, conn.connected_at = "connected", user_id, utcnow()
    conn.last_error = conn.last_error_at = None
    conn.oauth_state_hash = conn.oauth_state_expires_at = conn.oauth_user_id = None


async def finish_connect(
    session: AsyncSession, params: dict[str, str], factory: ChannelFactory
) -> tuple[MarketplaceConnection, uuid.UUID | None]:
    """The platform's redirect back to us. The state must match a pending authorisation
    started by a SUPERADMIN in the last 15 minutes; it is spent either way."""
    state = params.get("state") or ""
    conn: MarketplaceConnection | None = None
    if state:
        conn = (
            await session.exec(
                select(MarketplaceConnection).where(
                    MarketplaceConnection.oauth_state_hash == _hash(state)
                )
            )
        ).first()
    expires = conn.oauth_state_expires_at if conn else None
    if conn is None or expires is None or expires < utcnow():
        raise AppError(
            "MARKETPLACE_STATE_INVALID", "Tautan otorisasi tidak valid atau kedaluwarsa.", 400
        )
    user_id = conn.oauth_user_id
    conn.oauth_state_hash = conn.oauth_state_expires_at = None
    await session.flush()
    tokens = await factory(conn.platform, None).exchange(params, callback_url())
    _connected(conn, tokens, user_id)
    await session.flush()
    return conn, user_id


async def connect_credentials(
    session: AsyncSession,
    platform: str,
    fields: dict[str, str],
    user_id: uuid.UUID,
    factory: ChannelFactory,
) -> MarketplaceConnection:
    """Blibli: the seller's API key, checked with one call before it's stored."""
    channel = factory(platform, None)
    if channel.connect_mode != "credentials":
        raise AppError(
            "MARKETPLACE_OAUTH_ONLY", "Platform ini dihubungkan lewat halaman platformnya.", 422
        )
    tokens = await channel.exchange(fields, callback_url())
    conn = await get_connection(session, platform)
    _connected(conn, tokens, user_id)
    await session.flush()
    return conn


async def disconnect(session: AsyncSession, platform: str) -> MarketplaceConnection:
    """Stops syncing and forgets the tokens. Revoke the app on the platform's side too."""
    conn = await get_connection(session, platform)
    conn.status, conn.updated_at = "not_connected", utcnow()
    conn.secrets_enc = conn.access_expires_at = conn.refresh_expires_at = None
    await session.flush()
    return conn


async def fresh_channel(
    session: AsyncSession,
    conn: MarketplaceConnection,
    factory: ChannelFactory,
    *,
    force: bool = False,
) -> MarketplaceChannel:
    """The connected channel, with its access token refreshed first when it's about to end."""
    channel = factory(conn.platform, tokens_of(conn))
    due = conn.access_expires_at is not None and conn.access_expires_at < utcnow() + REFRESH_MARGIN
    if force or due:
        store_tokens(conn, await channel.refresh())
        await session.flush()
    return channel


# ---------------------------------------------------------------- importing orders


@dataclass
class _Counts:
    imported: int = 0
    updated: int = 0
    sold: int = 0
    returned: int = 0
    short: int = 0
    pushed: int = 0
    touched: set[uuid.UUID] = field(default_factory=lambda: set[uuid.UUID]())


def _note(platform: str, order_id: str, what: str) -> str:
    return f"{PLATFORM_LABELS.get(platform, platform)} {order_id}: {what}"[:300]


async def _reconcile_item(
    session: AsyncSession,
    order: MarketplaceOrder,
    item: MarketplaceOrderItem,
    counts: _Counts,
) -> None:
    """Make our stock match what this line should hold right now."""
    if item.variant_id is None:
        return
    want = 0 if order.status in RETURNED else item.quantity
    held = item.stock_applied + item.stock_short
    if want == held:
        return
    if want > held:
        variant = (await stock_service.lock_variants(session, [item.variant_id])).get(
            item.variant_id
        )
        available = variant.stock if variant else 0
        take = min(want - held, available)
        if take > 0:
            await stock_service.apply(
                session,
                [StockChange(item.variant_id, -take)],
                "marketplace_sale",
                marketplace_order_id=order.id,
                note=_note(order.platform, order.platform_order_id, "terjual"),
            )
        item.stock_applied += take
        item.stock_short += want - held - take
        counts.sold += take
        counts.short += want - held - take
    else:
        # Cancelled or returned: unwind what's short first, then give back what we took.
        give = held - want
        from_short = min(give, item.stock_short)
        item.stock_short -= from_short
        back = give - from_short
        if back > 0:
            await stock_service.apply(
                session,
                [StockChange(item.variant_id, back)],
                "cancel" if order.status == "cancelled" else "return",
                marketplace_order_id=order.id,
                note=_note(order.platform, order.platform_order_id, "batal/retur"),
            )
            item.stock_applied -= back
            counts.returned += back
    counts.touched.add(item.variant_id)


async def _mapping(session: AsyncSession, platform: str) -> dict[str, uuid.UUID]:
    rows = (
        await session.exec(
            select(MarketplaceListing).where(
                MarketplaceListing.platform == platform,
                col(MarketplaceListing.variant_id).is_not(None),
                col(MarketplaceListing.platform_sku).is_not(None),
            )
        )
    ).all()
    return {r.platform_sku: r.variant_id for r in rows if r.platform_sku and r.variant_id}


async def _remember_sku(
    session: AsyncSession, platform: str, sku: str, item_id: str | None, name: str
) -> None:
    exists = (
        await session.exec(
            select(MarketplaceListing.id).where(
                MarketplaceListing.platform == platform, MarketplaceListing.platform_sku == sku
            )
        )
    ).first()
    if exists is None:
        session.add(
            MarketplaceListing(
                platform=platform, platform_sku=sku, platform_item_id=item_id, name=name[:255]
            )
        )
        await session.flush()


async def import_order(
    session: AsyncSession,
    platform: str,
    o: ChannelOrder,
    mapping: dict[str, uuid.UUID],
    counts: _Counts,
) -> MarketplaceOrder:
    """Idempotent: importing the same order again only applies what changed."""
    row = (
        await session.exec(
            select(MarketplaceOrder).where(
                MarketplaceOrder.platform == platform,
                MarketplaceOrder.platform_order_id == o.platform_order_id,
            )
        )
    ).first()
    if row is None:
        row = MarketplaceOrder(
            platform=platform,
            platform_order_id=o.platform_order_id,
            status=o.status,
            ordered_at=o.ordered_at,
            platform_updated_at=o.updated_at,
            total=o.total,
        )
        session.add(row)
        await session.flush()
        for line in o.lines:
            session.add(
                MarketplaceOrderItem(
                    order_id=row.id,
                    platform_sku=line.platform_sku,
                    platform_item_id=line.platform_item_id,
                    name=line.name[:255],
                    variant_id=mapping.get(line.platform_sku),
                    quantity=line.quantity,
                    unit_price=line.unit_price,
                )
            )
            if line.platform_sku not in mapping:
                await _remember_sku(
                    session, platform, line.platform_sku, line.platform_item_id, line.name
                )
        await session.flush()
        counts.imported += 1
    elif row.platform_updated_at != o.updated_at or row.status != o.status:
        row.status, row.platform_updated_at, row.total = o.status, o.updated_at, o.total
        row.updated_at = utcnow()
        counts.updated += 1
    items = (
        await session.exec(
            select(MarketplaceOrderItem)
            .where(MarketplaceOrderItem.order_id == row.id)
            .order_by(col(MarketplaceOrderItem.id))
        )
    ).all()
    for item in items:
        await _reconcile_item(session, row, item, counts)
    await session.flush()
    return row


async def import_platform(
    session: AsyncSession, platform: str, channel: MarketplaceChannel, counts: _Counts
) -> None:
    conn = await get_connection(session, platform)
    now = utcnow()
    since = (conn.orders_synced_until or now - timedelta(days=FIRST_SYNC_DAYS)) - SYNC_OVERLAP
    orders = await channel.orders(since)
    mapping = await _mapping(session, platform)
    newest = conn.orders_synced_until
    for o in orders:
        await import_order(session, platform, o, mapping, counts)
        if newest is None or o.updated_at > newest:
            newest = o.updated_at
    # Platform listings: their SKUs (to map) and their stock (to compare).
    for listing in await channel.listings():
        row = (
            await session.exec(
                select(MarketplaceListing).where(
                    MarketplaceListing.platform == platform,
                    MarketplaceListing.platform_sku == listing.platform_sku,
                )
            )
        ).first()
        if row is None:
            row = MarketplaceListing(platform=platform, platform_sku=listing.platform_sku)
            session.add(row)
        row.platform_item_id, row.name = listing.platform_item_id, listing.name[:255]
        row.listed_stock, row.synced_at = listing.stock, now
        if listing.price is not None:
            row.listed_price = listing.price
    await session.flush()
    await auto_map(session, platform, counts)
    conn.orders_synced_until = newest or now
    conn.last_sync_at, conn.last_error, conn.updated_at = now, None, now
    await session.flush()


async def auto_map(session: AsyncSession, platform: str, counts: _Counts) -> int:
    """Link each unmapped platform SKU that equals one of our SKUs exactly (spaces trimmed).

    Skipped, for the admin to map by hand: a variant already linked to another SKU on this
    platform, a deleted variant, and one at 0 stock while the platform still lists stock,
    because mapping makes ours the truth (D9) and the next push would sell it out there.
    """
    unmapped = (
        await session.exec(
            select(MarketplaceListing).where(
                MarketplaceListing.platform == platform,
                col(MarketplaceListing.variant_id).is_(None),
                col(MarketplaceListing.platform_sku).is_not(None),
            )
        )
    ).all()
    by_sku = {(r.platform_sku or "").strip(): r for r in unmapped if (r.platform_sku or "").strip()}
    if not by_sku:
        return 0
    variants = (
        await session.exec(
            select(ProductVariant).where(
                col(ProductVariant.sku).in_(list(by_sku)),
                col(ProductVariant.deleted_at).is_(None),
            )
        )
    ).all()
    taken = set((await _mapping(session, platform)).values())
    linked = 0
    for v in variants:
        row = by_sku[v.sku]
        if v.id in taken or (v.stock == 0 and (row.listed_stock or 0) > 0):
            continue
        _, applied = await set_mapping(session, platform, row.platform_sku or "", v.id)
        taken.add(v.id)
        counts.sold += applied.sold
        counts.returned += applied.returned
        counts.short += applied.short
        counts.touched |= applied.touched
        linked += 1
    if linked:
        log.info("marketplace %s: %d SKU dipetakan otomatis", platform, linked)
    return linked


async def push_platform(
    session: AsyncSession, platform: str, channel: MarketplaceChannel, counts: _Counts
) -> None:
    """Our balance out to every mapped SKU whose listed stock differs (D9: ours is the truth)."""
    rows = (
        await session.exec(
            select(MarketplaceListing, ProductVariant.stock)
            .join(ProductVariant, col(ProductVariant.id) == col(MarketplaceListing.variant_id))
            .where(
                MarketplaceListing.platform == platform,
                col(MarketplaceListing.platform_sku).is_not(None),
            )
        )
    ).all()
    now = utcnow()
    for listing, ours in rows:
        if listing.listed_stock == ours or listing.platform_sku is None:
            continue
        await channel.push_stock(
            StockTarget(listing.platform_sku, listing.platform_item_id, ours, listing.listed_stock)
        )
        listing.listed_stock, listing.synced_at = ours, now
        counts.pushed += 1
    await session.flush()


async def connected_platforms(session: AsyncSession) -> list[str]:
    return list(
        (
            await session.exec(
                select(MarketplaceConnection.platform).where(
                    MarketplaceConnection.status == "connected"
                )
            )
        ).all()
    )


async def sync_all(
    session: AsyncSession,
    channel_for: ChannelFactory,
    *,
    commit: bool,
) -> list[SyncPlatformResult]:
    """Import from every connected platform, then push the balance to each.

    With `commit` (worker, jobs endpoint) each platform is its own transaction and a
    failing platform is recorded without stopping the others. Without it (an admin
    request) everything is flushed for AuditDep to commit, and errors are still recorded
    per platform. An access token about to end is refreshed first; one the platform
    refuses is refreshed once and the step retried, and if that fails too the connection
    is marked expired for the SUPERADMIN to reconnect.
    """
    results: dict[str, SyncPlatformResult] = {}
    channels: dict[str, MarketplaceChannel] = {}
    counts: dict[str, _Counts] = {}
    platforms = await connected_platforms(session)
    for phase in ("import", "push"):
        for platform in platforms:
            if phase == "push" and not results[platform].ok:
                continue
            c = counts.setdefault(platform, _Counts())
            step = import_platform if phase == "import" else push_platform
            try:
                conn = await get_connection(session, platform)
                if platform not in channels:
                    channels[platform] = await fresh_channel(session, conn, channel_for)
                try:
                    async with session.begin_nested():
                        await step(session, platform, channels[platform], c)
                except MarketplaceTokenError:
                    channels[platform] = await fresh_channel(session, conn, channel_for, force=True)
                    async with session.begin_nested():
                        await step(session, platform, channels[platform], c)
                results[platform] = SyncPlatformResult(
                    platform=platform,  # pyright: ignore[reportArgumentType]
                    ok=True,
                    orders_imported=c.imported,
                    orders_updated=c.updated,
                    units_sold=c.sold,
                    units_returned=c.returned,
                    units_short=c.short,
                    stock_pushed=c.pushed,
                )
            except AppError as exc:
                log.warning("marketplace sync %s %s failed: %s", platform, phase, exc.message)
                conn = await get_connection(session, platform)
                conn.last_error, conn.last_error_at = exc.message[:300], utcnow()
                if exc.code == "MARKETPLACE_TOKEN_EXPIRED":
                    conn.status = "expired"
                await push.marketplace_failed(session, platform, exc.message)
                await session.flush()
                results[platform] = SyncPlatformResult(
                    platform=platform,  # pyright: ignore[reportArgumentType]
                    ok=False,
                    error=exc.message,
                )
            if commit:
                await session.commit()
    for channel in channels.values():
        close = getattr(channel, "aclose", None)
        if close is not None:
            await close()
    return [results[p] for p in platforms]


# ---------------------------------------------------------------- mapping


async def list_listings(
    session: AsyncSession,
    *,
    platform: str | None,
    mapped: bool | None,
    q: str | None,
    offset: int,
    limit: int,
) -> tuple[list[ListingRead], int]:
    lt = sa.inspect(MarketplaceListing).local_table
    vt = sa.inspect(ProductVariant).local_table
    pt = sa.inspect(Product).local_table
    it = sa.inspect(MarketplaceOrderItem).local_table
    ot = sa.inspect(MarketplaceOrder).local_table
    pending = (
        sa.select(func.coalesce(func.sum(it.c.quantity), 0))
        .select_from(it.join(ot, ot.c.id == it.c.order_id))
        .where(
            it.c.variant_id.is_(None),
            it.c.platform_sku == lt.c.platform_sku,
            ot.c.platform == lt.c.platform,
            ot.c.status.not_in(RETURNED),
        )
        .scalar_subquery()
    )
    stmt = (
        sa.select(
            lt,
            vt.c.sku.label("our_sku"),
            vt.c.name.label("variant_name"),
            vt.c.stock.label("our_stock"),
            pt.c.name.label("product_name"),
            pending.label("pending_units"),
        )
        .select_from(
            lt.outerjoin(vt, vt.c.id == lt.c.variant_id).outerjoin(pt, pt.c.id == vt.c.product_id)
        )
        .where(lt.c.platform_sku.is_not(None))
    )
    if platform:
        stmt = stmt.where(lt.c.platform == platform)
    if mapped is True:
        stmt = stmt.where(lt.c.variant_id.is_not(None))
    elif mapped is False:
        stmt = stmt.where(lt.c.variant_id.is_(None))
    if q:
        like = like_pattern(q)
        stmt = stmt.where(
            or_(
                lt.c.platform_sku.ilike(like, escape="\\"),
                lt.c.name.ilike(like, escape="\\"),
                vt.c.sku.ilike(like, escape="\\"),
            )
        )
    total = int(
        (await fetch_rows(session, sa.select(func.count()).select_from(stmt.subquery())))[0][0]
    )
    rows = await fetch_rows(
        session,
        stmt.order_by(lt.c.variant_id.is_not(None), lt.c.platform, lt.c.platform_sku)
        .offset(offset)
        .limit(limit),
    )
    return [
        ListingRead(
            id=r.id,
            platform=r.platform,
            platform_sku=r.platform_sku,
            platform_item_id=r.platform_item_id,
            name=r.name,
            variant_id=r.variant_id,
            sku=r.our_sku,
            product_name=r.product_name,
            variant_name=r.variant_name,
            listed_stock=r.listed_stock,
            our_stock=r.our_stock,
            mismatch=r.variant_id is not None
            and r.listed_stock is not None
            and r.listed_stock != r.our_stock,
            pending_units=int(r.pending_units or 0),
            synced_at=r.synced_at,
        )
        for r in rows
    ], total


async def set_mapping(
    session: AsyncSession, platform: str, platform_sku: str, variant_id: uuid.UUID | None
) -> tuple[uuid.UUID | None, _Counts]:
    """Link (or unlink) a platform SKU. Returns the previous variant and what was applied."""
    counts = _Counts()
    row = (
        await session.exec(
            select(MarketplaceListing).where(
                MarketplaceListing.platform == platform,
                MarketplaceListing.platform_sku == platform_sku,
            )
        )
    ).first()
    if row is None:
        row = MarketplaceListing(platform=platform, platform_sku=platform_sku)
        session.add(row)
        await session.flush()
    before = row.variant_id
    if variant_id == before:
        return before, counts
    if variant_id is not None:
        variant = await session.get(ProductVariant, variant_id)
        if variant is None or variant.deleted_at is not None:
            raise AppError("NOT_FOUND", "Varian tidak ditemukan.", 404, {"field": "variant_id"})
        other = (
            await session.exec(
                select(MarketplaceListing).where(
                    MarketplaceListing.platform == platform,
                    MarketplaceListing.variant_id == variant_id,
                    MarketplaceListing.id != row.id,
                )
            )
        ).first()
        if other is not None and other.platform_sku is not None:
            raise AppError(
                "VARIANT_ALREADY_MAPPED",
                f"Varian ini sudah terhubung ke SKU {other.platform_sku} di platform ini.",
                409,
                {"platform_sku": other.platform_sku, "field": "variant_id"},
            )
        if other is not None:
            # A row that only held the listed price (R23): keep the price, drop the row.
            row.listed_price = row.listed_price or other.listed_price
            await session.delete(other)
            await session.flush()
    row.variant_id, row.updated_at = variant_id, utcnow()
    await session.flush()
    if variant_id is not None:
        # Lines that waited for this SKU now take the stock.
        waiting = (
            await session.exec(
                select(MarketplaceOrderItem, MarketplaceOrder)
                .join(
                    MarketplaceOrder, col(MarketplaceOrder.id) == col(MarketplaceOrderItem.order_id)
                )
                .where(
                    MarketplaceOrder.platform == platform,
                    MarketplaceOrderItem.platform_sku == platform_sku,
                    col(MarketplaceOrderItem.variant_id).is_(None),
                )
                .order_by(col(MarketplaceOrder.ordered_at))
            )
        ).all()
        for item, order in waiting:
            item.variant_id = variant_id
            await _reconcile_item(session, order, item, counts)
        await session.flush()
    return before, counts


# ---------------------------------------------------------------- products from platform listings

PLACEHOLDER_WEIGHT_GRAMS = 1000
"""Platforms don't send weight with a listing; staff set the real one before activating."""
_SKU_BAD = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass
class ImportSkipped:
    platform_sku: str
    reason: str


@dataclass
class ImportResult:
    products: int = 0
    variants: int = 0
    skipped: list[ImportSkipped] = field(default_factory=lambda: list[ImportSkipped]())


def our_sku(platform_sku: str, platform_item_id: str | None) -> str:
    """A platform SKU as one of ours: ours allow only letters, digits, `.`, `_` and `-`, upper case.
    A listing with no SKU of its own (the platform's ids instead) gets one from those ids."""
    sku = _SKU_BAD.sub("-", platform_sku.strip()).strip("-").upper()
    if not sku or platform_sku == platform_item_id:
        sku = "MP-" + _SKU_BAD.sub("-", platform_item_id or platform_sku).strip("-").upper()
    return sku[:64]


async def import_products(session: AsyncSession, platform: str, user_id: uuid.UUID) -> ImportResult:
    """Every unmapped SKU of a platform becomes a variant of a new **draft** product, mapped.

    One product per platform item, one variant per platform SKU, with the platform's name and
    price and a placeholder weight. Opening stock is the platform's stock plus the units of
    orders already waiting for that SKU: mapping then takes those units again, so we end at
    exactly what the platform shows (it took them when the orders came in).
    """
    result = ImportResult()
    rows = (
        await session.exec(
            select(MarketplaceListing)
            .where(
                MarketplaceListing.platform == platform,
                col(MarketplaceListing.variant_id).is_(None),
                col(MarketplaceListing.platform_sku).is_not(None),
            )
            .order_by(col(MarketplaceListing.name), col(MarketplaceListing.platform_sku))
        )
    ).all()
    if not rows:
        return result
    waiting = dict(
        (
            await session.exec(
                select(MarketplaceOrderItem.platform_sku, func.sum(MarketplaceOrderItem.quantity))
                .join(
                    MarketplaceOrder, col(MarketplaceOrder.id) == col(MarketplaceOrderItem.order_id)
                )
                .where(
                    MarketplaceOrder.platform == platform,
                    col(MarketplaceOrderItem.variant_id).is_(None),
                    col(MarketplaceOrder.status).not_in(RETURNED),
                )
                .group_by(col(MarketplaceOrderItem.platform_sku))
            )
        ).all()
    )
    taken = set(
        (
            await session.exec(
                select(ProductVariant.sku).where(
                    col(ProductVariant.sku).in_(
                        [our_sku(r.platform_sku or "", r.platform_item_id) for r in rows]
                    )
                )
            )
        ).all()
    )
    groups: dict[str, list[tuple[MarketplaceListing, str]]] = {}
    for r in rows:
        raw = r.platform_sku or ""
        sku = our_sku(raw, r.platform_item_id)
        if sku in taken:
            result.skipped.append(ImportSkipped(raw, f"SKU {sku} sudah ada di toko"))
            continue
        taken.add(sku)
        item = (r.platform_item_id or raw).split(":")[0]
        groups.setdefault(item, []).append((r, sku))
    for listings in groups.values():
        first = listings[0][0]
        name = (first.name or first.platform_sku or "Produk").strip()[:160] or "Produk"
        keep, extra = listings[:50], listings[50:]
        for r, _ in extra:
            result.skipped.append(ImportSkipped(r.platform_sku or "", "lebih dari 50 varian"))
        body = ProductCreate(
            name=name,
            is_active=False,
            variants=[
                VariantCreate(
                    sku=sku,
                    name="Default" if len(keep) == 1 else (r.platform_sku or sku)[:80],
                    price=max(r.listed_price or 0, 0),
                    weight_grams=PLACEHOLDER_WEIGHT_GRAMS,
                    stock=max(r.listed_stock or 0, 0) + int(waiting.get(r.platform_sku or "") or 0),
                    position=i,
                )
                for i, (r, sku) in enumerate(keep)
            ],
        )
        product = await catalog.create_product(session, body, user_id)
        variants = {
            v.sku: v
            for v in (
                await session.exec(
                    select(ProductVariant).where(ProductVariant.product_id == product.id)
                )
            ).all()
        }
        for r, sku in keep:
            await set_mapping(session, platform, r.platform_sku or "", variants[sku].id)
        result.products += 1
        result.variants += len(keep)
    return result


# ---------------------------------------------------------------- stock balance + replenishment


@dataclass(frozen=True)
class Forecast:
    stock_min_date: date | None
    reorder_date: date | None


def forecast(
    stock: int, minimum: int, sold: int, window_days: int, lead_days: int | None, today: date
) -> Forecast:
    """Days until stock reaches the minimum at the average rate, in whole days (rounded down,
    so the reminder comes early rather than late). No sales → no date."""
    if sold <= 0:
        return Forecast(None, None)
    if stock <= minimum:
        hit = today
    else:
        # (stock - minimum) / (sold / window), floored, integer maths only.
        hit = today + timedelta(days=(stock - minimum) * window_days // sold)
    return Forecast(hit, hit - timedelta(days=lead_days or 0))


async def _sold_by_variant(
    session: AsyncSession, variant_ids: list[uuid.UUID], window_days: int, today: date
) -> tuple[dict[uuid.UUID, int], dict[uuid.UUID, int]]:
    start, end = wib_range(today - timedelta(days=window_days - 1), today)
    shop = {
        r.variant_id: int(r.qty or 0)
        for r in await fetch_rows(
            session,
            sa.select(
                sales_by_variant.c.variant_id, func.sum(sales_by_variant.c.quantity).label("qty")
            )
            .where(
                sales_by_variant.c.day >= start,
                sales_by_variant.c.day < end,
                sales_by_variant.c.variant_id.in_(variant_ids),
            )
            .group_by(sales_by_variant.c.variant_id),
        )
    }
    it = sa.inspect(MarketplaceOrderItem).local_table
    ot = sa.inspect(MarketplaceOrder).local_table
    market = {
        r.variant_id: int(r.qty or 0)
        for r in await fetch_rows(
            session,
            sa.select(it.c.variant_id, func.sum(it.c.quantity).label("qty"))
            .select_from(it.join(ot, ot.c.id == it.c.order_id))
            .where(
                ot.c.ordered_at >= start,
                ot.c.ordered_at < end,
                ot.c.status.not_in(RETURNED),
                it.c.variant_id.in_(variant_ids),
            )
            .group_by(it.c.variant_id),
        )
    }
    return shop, market


MAX_STOCK_ROWS = 5_000


async def stock_rows(
    session: AsyncSession, *, q: str | None, today: date | None = None
) -> list[StockRow]:
    """Every active variant's balance and forecast, soonest reorder first. Computed in Python;
    a few thousand variants at most for this shop (MAX_STOCK_ROWS)."""
    today = today or today_wib()
    settings = await get_settings_row(session)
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
    variants = await fetch_rows(
        session, stmt.order_by(func.lower(pt.c.name), vt.c.position).limit(MAX_STOCK_ROWS)
    )
    ids = [v.id for v in variants]
    shop, market = await _sold_by_variant(session, ids, settings.sales_window_days, today)
    listings = (
        await session.exec(
            select(MarketplaceListing).where(
                col(MarketplaceListing.variant_id).in_(ids),
                col(MarketplaceListing.platform_sku).is_not(None),
            )
        )
    ).all()
    by_variant: dict[uuid.UUID, list[MarketplaceListing]] = {}
    for listing in listings:
        if listing.variant_id:
            by_variant.setdefault(listing.variant_id, []).append(listing)
    it = sa.inspect(MarketplaceOrderItem).local_table
    short = {
        r.variant_id: int(r.short or 0)
        for r in await fetch_rows(
            session,
            sa.select(it.c.variant_id, func.sum(it.c.stock_short).label("short"))
            .where(it.c.variant_id.in_(ids), it.c.stock_short > 0)
            .group_by(it.c.variant_id),
        )
    }
    due_by = today + timedelta(days=settings.reminder_days)
    rows: list[StockRow] = []
    for v in variants:
        minimum = v.reorder_point if v.reorder_point is not None else v.low_stock_threshold
        sold = shop.get(v.id, 0) + market.get(v.id, 0)
        f = forecast(v.stock, minimum, sold, settings.sales_window_days, v.lead_time_days, today)
        plats = [
            PlatformStock(
                platform=listing.platform,  # pyright: ignore[reportArgumentType]
                platform_sku=listing.platform_sku,
                listed_stock=listing.listed_stock,
                mismatch=listing.listed_stock is not None and listing.listed_stock != v.stock,
            )
            for listing in sorted(
                by_variant.get(v.id, []), key=lambda x: PLATFORMS.index(x.platform)
            )  # pyright: ignore[reportArgumentType]
        ]
        rows.append(
            StockRow(
                variant_id=v.id,
                product_id=v.product_id,
                product_name=v.product_name,
                variant_name=v.name,
                sku=v.sku,
                stock=v.stock,
                reorder_point=minimum,
                reorder_point_set=v.reorder_point is not None,
                lead_time_days=v.lead_time_days,
                sold_shop=shop.get(v.id, 0),
                sold_marketplaces=market.get(v.id, 0),
                avg_daily_sales=round(sold / settings.sales_window_days, 2),
                stock_min_date=f.stock_min_date,
                reorder_date=f.reorder_date,
                reorder_due=f.reorder_date is not None and f.reorder_date <= due_by,
                platforms=plats,
                mismatch=any(p.mismatch for p in plats),
                oversold_units=short.get(v.id, 0),
            )
        )
    rows.sort(key=lambda r: (r.reorder_date is None, r.reorder_date or today, r.product_name))
    return rows


async def update_replenishment(
    session: AsyncSession, variant_id: uuid.UUID, fields: dict[str, int | None]
) -> tuple[dict[str, int | None], dict[str, int | None]]:
    v = await session.get(ProductVariant, variant_id)
    if v is None or v.deleted_at is not None:
        raise AppError("NOT_FOUND", "Varian tidak ditemukan.", 404)
    before = {k: getattr(v, k) for k in fields}
    for k, value in fields.items():
        setattr(v, k, value)
    v.updated_at = utcnow()
    await session.flush()
    return before, {k: getattr(v, k) for k in fields}


async def reorder_reminders(
    session: AsyncSession, limit: int = 5
) -> tuple[int, list[ReorderReminder]]:
    """For the dashboard (A12): variants whose reorder date is within the reminder window."""
    due = [r for r in await stock_rows(session, q=None) if r.reorder_due and r.reorder_date]
    return (
        len(due),
        [
            ReorderReminder(
                variant_id=r.variant_id,
                product_name=r.product_name,
                variant_name=r.variant_name,
                sku=r.sku,
                stock=r.stock,
                reorder_date=r.reorder_date,  # pyright: ignore[reportArgumentType]
            )
            for r in due[:limit]
        ],
    )


# ---------------------------------------------------------------- daily sales and orders


async def daily_sales(session: AsyncSession, date_from: date, date_to: date) -> DailySales:
    """Per WIB day: our shop (from `sales_daily`, D5) next to each platform's imported orders."""
    start, end = wib_range(date_from, date_to)
    rows: list[DailySalesRow] = []
    for r in await fetch_rows(
        session,
        sa.select(
            sales_daily.c.day,
            sales_daily.c.orders,
            sales_daily.c["items"].label("units"),
            sales_daily.c.revenue,
        )
        .where(sales_daily.c.day >= start, sales_daily.c.day < end)
        .order_by(sales_daily.c.day),
    ):
        rows.append(
            DailySalesRow(
                day=r.day.astimezone(WIB).date(),
                channel="shop",
                orders=int(r.orders or 0),
                quantity=int(r.units or 0),
                revenue=int(r.revenue or 0),
            )
        )
    it = sa.inspect(MarketplaceOrderItem).local_table
    ot = sa.inspect(MarketplaceOrder).local_table
    day = func.date(func.timezone("Asia/Jakarta", ot.c.ordered_at))
    for r in await fetch_rows(
        session,
        sa.select(
            day.label("day"),
            ot.c.platform,
            func.count(sa.distinct(ot.c.id)).label("orders"),
            func.sum(it.c.quantity).label("qty"),
            func.sum(it.c.quantity * it.c.unit_price).label("revenue"),
        )
        .select_from(ot.join(it, it.c.order_id == ot.c.id))
        .where(ot.c.ordered_at >= start, ot.c.ordered_at < end, ot.c.status.not_in(RETURNED))
        .group_by(day, ot.c.platform),
    ):
        rows.append(
            DailySalesRow(
                day=r.day,
                channel=r.platform,
                orders=int(r.orders),
                quantity=int(r.qty or 0),
                revenue=int(r.revenue or 0),
            )
        )
    order = ["shop", *PLATFORMS]
    rows.sort(key=lambda x: (x.day, order.index(x.channel)))
    return DailySales(date_from=date_from, date_to=date_to, rows=rows)


async def list_orders(
    session: AsyncSession,
    *,
    platform: str | None,
    status: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    offset: int,
    limit: int,
) -> tuple[list[MarketplaceOrderRead], int]:
    stmt = select(MarketplaceOrder)
    if platform:
        stmt = stmt.where(MarketplaceOrder.platform == platform)
    if status:
        stmt = stmt.where(MarketplaceOrder.status == status)
    if date_from:
        stmt = stmt.where(col(MarketplaceOrder.ordered_at) >= date_from)
    if date_to:
        stmt = stmt.where(col(MarketplaceOrder.ordered_at) < date_to)
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    orders = (
        await session.exec(
            stmt.order_by(col(MarketplaceOrder.ordered_at).desc(), col(MarketplaceOrder.id))
            .offset(offset)
            .limit(limit)
        )
    ).all()
    items = (
        await session.exec(
            select(MarketplaceOrderItem, ProductVariant.sku)
            .join(
                ProductVariant,
                col(ProductVariant.id) == col(MarketplaceOrderItem.variant_id),
                isouter=True,
            )
            .where(col(MarketplaceOrderItem.order_id).in_([o.id for o in orders]))
            .order_by(col(MarketplaceOrderItem.id))
        )
    ).all()
    by_order: dict[uuid.UUID, list[MarketplaceOrderItemRead]] = {}
    for item, sku in items:
        by_order.setdefault(item.order_id, []).append(
            MarketplaceOrderItemRead(
                platform_sku=item.platform_sku,
                name=item.name,
                variant_id=item.variant_id,
                sku=sku,
                quantity=item.quantity,
                unit_price=item.unit_price,
                stock_applied=item.stock_applied,
                stock_short=item.stock_short,
            )
        )
    return [
        MarketplaceOrderRead(
            id=o.id,
            platform=o.platform,  # pyright: ignore[reportArgumentType]
            platform_order_id=o.platform_order_id,
            status=o.status,  # pyright: ignore[reportArgumentType]
            ordered_at=o.ordered_at,
            total=o.total,
            items=by_order.get(o.id, []),
        )
        for o in orders
    ], total
