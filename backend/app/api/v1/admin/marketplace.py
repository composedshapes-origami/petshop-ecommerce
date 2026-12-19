"""Admin: marketplace channels and one stock balance (A19, R24). Permission key `marketplace`.

Connecting a platform is SUPERADMIN only (R24). Real connectors don't exist yet
(open question 11); with MARKETPLACE_CHANNELS=fake a local run gets in-memory
platforms and a test-order button.
"""

import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Query

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError
from app.core.permissions import is_superadmin, require_permission
from app.integrations.marketplaces import get_marketplace_channel
from app.models.auth import User
from app.models.base import utcnow
from app.models.marketplace import Platform
from app.schemas.common import Page
from app.schemas.marketplace import (
    BlibliCredentials,
    ChannelRead,
    ConnectStart,
    DailySales,
    DailySalesParams,
    FakeOrderIn,
    ImportProductsIn,
    ImportProductsResult,
    ImportSkippedRead,
    ListingFilters,
    ListingRead,
    MappingIn,
    MarketplaceOrderFilters,
    MarketplaceOrderRead,
    MarketplaceSettingsIn,
    MarketplaceSettingsRead,
    StockFilters,
    StockRow,
    StockRowUpdate,
    SyncPlatformResult,
    SyncResult,
)
from app.services import marketplace as svc
from app.services.reports import today_wib

router = admin_router("/marketplace", "admin-marketplace")

CanList = Annotated[User, Depends(require_permission("marketplace", "list"))]
CanView = Annotated[User, Depends(require_permission("marketplace", "view"))]
CanUpdate = Annotated[User, Depends(require_permission("marketplace", "update"))]
CanCreateProducts = Annotated[User, Depends(require_permission("products", "create"))]


async def _superadmin(session: SessionDep, user: User) -> None:
    if not await is_superadmin(session, user):
        raise AppError(
            "SUPERADMIN_ONLY",
            "Hanya SUPERADMIN yang bisa menghubungkan platform.",
            403,
            {"menu": "marketplace", "action": "update"},
        )


# ---------------------------------------------------------------- channels


@router.get(
    "/channels",
    response_model=list[ChannelRead],
    status_code=200,
    summary="The five platforms: connection status, SKU counts, last sync",
    name="list_channels",
)
async def list_channels(session: SessionDep, _: CanList) -> list[ChannelRead]:
    return await svc.list_channels(session)


@router.post(
    "/channels/{platform}/connect",
    response_model=ConnectStart,
    status_code=200,
    summary="Start connecting a platform (SUPERADMIN only): where to send the browser",
    name="connect",
)
async def connect(
    session: SessionDep, user: CanUpdate, audit: AuditDep, platform: Platform
) -> ConnectStart:
    await _superadmin(session, user)
    url = await svc.start_connect(session, platform, user.id, get_marketplace_channel)
    audit.record("marketplace_connection", platform, after={"step": "authorize"}, platform=platform)
    return ConnectStart(mode="credentials" if url is None else "oauth", authorize_url=url)


@router.post(
    "/channels/{platform}/credentials",
    response_model=list[ChannelRead],
    status_code=200,
    summary="Connect a platform with the seller's API key (Blibli; SUPERADMIN only)",
    name="connect_credentials",
)
async def connect_credentials(
    session: SessionDep,
    user: CanUpdate,
    audit: AuditDep,
    platform: Platform,
    body: BlibliCredentials,
) -> list[ChannelRead]:
    await _superadmin(session, user)
    conn = await svc.connect_credentials(
        session, platform, body.model_dump(), user.id, get_marketplace_channel
    )
    # The keys themselves are never logged (D27).
    audit.record(
        "marketplace_connection",
        conn.id,
        after={"status": conn.status, "shop": conn.shop_name},
        platform=platform,
    )
    return await svc.list_channels(session)


@router.post(
    "/channels/{platform}/disconnect",
    response_model=list[ChannelRead],
    status_code=200,
    summary="Stop syncing a platform (SUPERADMIN only)",
    name="disconnect",
)
async def disconnect(
    session: SessionDep, user: CanUpdate, audit: AuditDep, platform: Platform
) -> list[ChannelRead]:
    await _superadmin(session, user)
    conn = await svc.disconnect(session, platform)
    audit.record(
        "marketplace_connection", conn.id, after={"status": conn.status}, platform=platform
    )
    return await svc.list_channels(session)


@router.post(
    "/sync",
    response_model=SyncResult,
    status_code=200,
    summary="Import platform orders now and push our stock balance",
    name="sync",
)
async def sync(session: SessionDep, _: CanUpdate, audit: AuditDep) -> SyncResult:
    results = await svc.sync_all(session, get_marketplace_channel, commit=False)
    audit.record(
        "marketplace_sync", None, results=[r.model_dump(exclude_none=True) for r in results]
    )
    return SyncResult(platforms=results)


# ---------------------------------------------------------------- SKU mapping


@router.get(
    "/listings",
    response_model=Page[ListingRead],
    status_code=200,
    summary="Platform SKUs, unmapped first",
    name="list_listings",
)
async def list_listings(
    session: SessionDep, _: CanList, q: Annotated[ListingFilters, Query()]
) -> Page[ListingRead]:
    items, total = await svc.list_listings(
        session,
        platform=q.platform,
        mapped=q.mapped,
        q=q.q,
        offset=q.offset,
        limit=q.page_size,
    )
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.put(
    "/listings/mapping",
    response_model=SyncResult,
    status_code=200,
    summary="Link a platform SKU to our variant (or unlink it)",
    name="set_mapping",
)
async def set_mapping(
    session: SessionDep, _: CanUpdate, audit: AuditDep, body: MappingIn
) -> SyncResult:
    before, counts = await svc.set_mapping(
        session, body.platform, body.platform_sku, body.variant_id
    )
    audit.record(
        "marketplace_listing",
        body.platform_sku,
        before={"variant_id": str(before) if before else None},
        after={"variant_id": str(body.variant_id) if body.variant_id else None},
        platform=body.platform,
        units_applied=counts.sold,
    )
    return SyncResult(
        platforms=[
            SyncPlatformResult(
                platform=body.platform, ok=True, units_sold=counts.sold, units_short=counts.short
            )
        ]
    )


@router.post(
    "/listings/import-products",
    response_model=ImportProductsResult,
    status_code=200,
    summary="Make draft products from a platform's unmapped SKUs and map them",
    name="import_products",
)
async def import_products(
    session: SessionDep,
    _: CanCreateProducts,
    user: CanUpdate,
    audit: AuditDep,
    body: ImportProductsIn,
) -> ImportProductsResult:
    result = await svc.import_products(session, body.platform, user.id)
    audit.record(
        "marketplace_listing",
        None,
        platform=body.platform,
        products=result.products,
        variants=result.variants,
        skipped=len(result.skipped),
    )
    return ImportProductsResult(
        products=result.products,
        variants=result.variants,
        skipped=[
            ImportSkippedRead(platform_sku=x.platform_sku, reason=x.reason) for x in result.skipped
        ],
    )


# ---------------------------------------------------------------- stock balance + replenishment


@router.get(
    "/stock",
    response_model=Page[StockRow],
    status_code=200,
    summary="One balance per variant, platform stock, mismatches and reorder dates",
    name="list_stock",
)
async def list_stock(
    session: SessionDep, _: CanList, q: Annotated[StockFilters, Query()]
) -> Page[StockRow]:
    rows = await svc.stock_rows(session, q=q.q)
    if q.mismatch:
        rows = [r for r in rows if r.mismatch or r.oversold_units]
    if q.reorder_due:
        rows = [r for r in rows if r.reorder_due]
    return Page(
        items=rows[q.offset : q.offset + q.page_size],
        total=len(rows),
        page=q.page,
        page_size=q.page_size,
    )


@router.patch(
    "/stock/{variant_id}",
    response_model=StockRowUpdate,
    status_code=200,
    summary="Set a variant's minimum stock and supplier lead time",
    name="update_stock_row",
)
async def update_stock_row(
    session: SessionDep, _: CanUpdate, audit: AuditDep, variant_id: uuid.UUID, body: StockRowUpdate
) -> StockRowUpdate:
    before, after = await svc.update_replenishment(
        session, variant_id, body.model_dump(exclude_unset=True)
    )
    audit.record("variant", variant_id, before=before, after=after)
    return StockRowUpdate.model_validate(after)


@router.get(
    "/settings",
    response_model=MarketplaceSettingsRead,
    status_code=200,
    summary="Replenishment settings: sales window and reminder days",
    name="get_settings",
)
async def get_settings_(session: SessionDep, _: CanView) -> MarketplaceSettingsRead:
    row = await svc.get_settings_row(session)
    return MarketplaceSettingsRead(
        sales_window_days=row.sales_window_days, reminder_days=row.reminder_days
    )


@router.put(
    "/settings",
    response_model=MarketplaceSettingsRead,
    status_code=200,
    summary="Change the replenishment settings",
    name="update_settings",
)
async def update_settings(
    session: SessionDep, _: CanUpdate, audit: AuditDep, body: MarketplaceSettingsIn
) -> MarketplaceSettingsRead:
    row = await svc.get_settings_row(session)
    before = {"sales_window_days": row.sales_window_days, "reminder_days": row.reminder_days}
    row.sales_window_days, row.reminder_days = body.sales_window_days, body.reminder_days
    row.updated_at = utcnow()
    await session.flush()
    audit.record("marketplace_settings", "1", before=before, after=body.model_dump())
    return MarketplaceSettingsRead.model_validate(body.model_dump())


# ---------------------------------------------------------------- sales and orders


@router.get(
    "/sales/daily",
    response_model=DailySales,
    status_code=200,
    summary="Orders, units and revenue per WIB day: our shop next to each platform",
    name="daily_sales",
)
async def daily_sales(
    session: SessionDep, _: CanList, q: Annotated[DailySalesParams, Query()]
) -> DailySales:
    date_to = q.date_to or today_wib()
    date_from = q.date_from or date_to - timedelta(days=13)
    return await svc.daily_sales(session, date_from, date_to)


@router.get(
    "/orders",
    response_model=Page[MarketplaceOrderRead],
    status_code=200,
    summary="Imported platform orders, newest first",
    name="list_orders",
)
async def list_orders(
    session: SessionDep, _: CanList, q: Annotated[MarketplaceOrderFilters, Query()]
) -> Page[MarketplaceOrderRead]:
    items, total = await svc.list_orders(
        session,
        platform=q.platform,
        status=q.status,
        date_from=q.date_from,
        date_to=q.date_to,
        offset=q.offset,
        limit=q.page_size,
    )
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.post(
    "/dev/fake-order",
    response_model=SyncResult,
    status_code=200,
    summary="Local runs only: an order on a pretend platform, then a sync",
    name="fake_order",
)
async def fake_order(
    session: SessionDep, _: CanUpdate, audit: AuditDep, body: FakeOrderIn
) -> SyncResult:
    from app.integrations.marketplaces.fake import FakeMarketplaceChannel

    channel = get_marketplace_channel(body.platform) if not get_settings().is_production else None
    if not isinstance(channel, FakeMarketplaceChannel):
        raise AppError("NOT_FOUND", "Tidak ditemukan.", 404)
    channel.add_order(
        body.platform_order_id,
        [(body.platform_sku, body.quantity, body.unit_price)],
        status=body.status,
    )
    results = await svc.sync_all(session, get_marketplace_channel, commit=False)
    audit.record("marketplace_fake_order", body.platform_order_id, platform=body.platform)
    return SyncResult(platforms=results)
