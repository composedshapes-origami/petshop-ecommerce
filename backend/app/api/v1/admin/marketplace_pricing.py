"""Admin: marketplace pricing (A18, R23). Permission key `marketplace`.

Fee sets are dated rate data per platform, category and seller program. The
calculator only recommends prices; nothing is pushed to the platforms (D40).
"""

import uuid
from typing import Annotated

from fastapi import Depends, Query, Response

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.models.marketplace import Platform
from app.schemas.common import Page
from app.schemas.marketplace import (
    FeeSetFilters,
    FeeSetIn,
    FeeSetRead,
    ListedPriceIn,
    PriceQuoteIn,
    PriceQuoteRead,
    PricingParams,
    VariantPricing,
)
from app.services import marketplace_pricing as svc

router = admin_router("/marketplace", "admin-marketplace-pricing")

CanList = Annotated[User, Depends(require_permission("marketplace", "list"))]
CanView = Annotated[User, Depends(require_permission("marketplace", "view"))]
CanCreate = Annotated[User, Depends(require_permission("marketplace", "create"))]
CanUpdate = Annotated[User, Depends(require_permission("marketplace", "update"))]
CanDelete = Annotated[User, Depends(require_permission("marketplace", "delete"))]


@router.get(
    "/pricing",
    response_model=Page[VariantPricing],
    status_code=200,
    summary="Recommended selling price per variant and platform",
    name="list",
)
async def list_pricing(
    session: SessionDep, _: CanList, q: Annotated[PricingParams, Query()]
) -> Page[VariantPricing]:
    items, total = await svc.list_pricing(session, q)
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.post(
    "/pricing/quote",
    response_model=PriceQuoteRead,
    status_code=200,
    summary="One calculation with its breakdown: price → payout, or payout → price",
    name="quote",
)
async def quote(session: SessionDep, _: CanView, body: PriceQuoteIn) -> PriceQuoteRead:
    return svc.quote(await svc.get_fee_set(session, body.fee_set_id), body)


@router.put(
    "/pricing/{variant_id}/{platform}/listed-price",
    response_model=ListedPriceIn,
    status_code=200,
    summary="Record the price the variant is listed at on a platform",
    name="set_listed_price",
)
async def set_listed_price(
    session: SessionDep,
    _: CanUpdate,
    audit: AuditDep,
    variant_id: uuid.UUID,
    platform: Platform,
    body: ListedPriceIn,
) -> ListedPriceIn:
    before, after = await svc.set_listed_price(session, variant_id, platform, body.listed_price)
    audit.record(
        "marketplace_listing",
        variant_id,
        before={"listed_price": before},
        after={"listed_price": after},
        platform=platform,
    )
    return ListedPriceIn(listed_price=after)


# ---------------------------------------------------------------- fee sets


@router.get(
    "/fee-sets",
    response_model=Page[FeeSetRead],
    status_code=200,
    summary="Fee rate sets, newest first per platform",
    name="list_fee_sets",
)
async def list_fee_sets(
    session: SessionDep, _: CanList, q: Annotated[FeeSetFilters, Query()]
) -> Page[FeeSetRead]:
    items, total = await svc.list_fee_sets(session, q, q.platform)
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.get(
    "/fee-sets/{fee_set_id}",
    response_model=FeeSetRead,
    status_code=200,
    summary="One fee rate set",
    name="get_fee_set",
)
async def get_fee_set(session: SessionDep, _: CanView, fee_set_id: uuid.UUID) -> FeeSetRead:
    return await svc.fee_set_read(session, await svc.get_fee_set(session, fee_set_id))


@router.post(
    "/fee-sets",
    response_model=FeeSetRead,
    status_code=201,
    summary="Add a dated fee rate set",
    name="create_fee_set",
)
async def create_fee_set(
    session: SessionDep, _: CanCreate, audit: AuditDep, body: FeeSetIn
) -> FeeSetRead:
    read = await svc.fee_set_read(session, await svc.create_fee_set(session, body))
    audit.record("marketplace_fee_set", read.id, after=svc.fee_set_snapshot(read))
    return read


@router.put(
    "/fee-sets/{fee_set_id}",
    response_model=FeeSetRead,
    status_code=200,
    summary="Change a fee rate set (its lines are replaced)",
    name="update_fee_set",
)
async def update_fee_set(
    session: SessionDep, _: CanUpdate, audit: AuditDep, fee_set_id: uuid.UUID, body: FeeSetIn
) -> FeeSetRead:
    fs = await svc.get_fee_set(session, fee_set_id)
    before = svc.fee_set_snapshot(await svc.fee_set_read(session, fs))
    read = await svc.fee_set_read(session, await svc.update_fee_set(session, fs, body))
    audit.record("marketplace_fee_set", read.id, before=before, after=svc.fee_set_snapshot(read))
    return read


@router.delete(
    "/fee-sets/{fee_set_id}",
    status_code=204,
    summary="Delete a fee rate set",
    name="delete_fee_set",
)
async def delete_fee_set(
    session: SessionDep, _: CanDelete, audit: AuditDep, fee_set_id: uuid.UUID
) -> Response:
    fs = await svc.get_fee_set(session, fee_set_id)
    before = svc.fee_set_snapshot(await svc.fee_set_read(session, fs))
    await svc.delete_fee_set(session, fs)
    audit.record("marketplace_fee_set", fee_set_id, before=before)
    return Response(status_code=204)
