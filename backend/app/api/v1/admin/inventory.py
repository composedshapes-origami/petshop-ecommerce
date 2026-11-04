"""Admin: inventory (A3, R4, D9). Permission key `inventory`."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy import func
from sqlmodel import col, select

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.models.catalog import ProductVariant, StockMovement, StockReason
from app.schemas.catalog import InventoryItem, Restock, StockMovementRead, StockSet, VariantRead
from app.schemas.common import Page, PageParams
from app.services import catalog
from app.services import stock as stock_service
from app.services.stock import StockChange

router = admin_router("/inventory", "admin-inventory")

CanList = Annotated[User, Depends(require_permission("inventory", "list"))]
CanView = Annotated[User, Depends(require_permission("inventory", "view"))]
CanUpdate = Annotated[User, Depends(require_permission("inventory", "update"))]


class InventoryFilters(PageParams):
    q: str | None = None
    low_stock: bool | None = None
    product_id: uuid.UUID | None = None


class MovementFilters(PageParams):
    variant_id: uuid.UUID | None = None
    reason: StockReason | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


@router.get(
    "",
    response_model=Page[InventoryItem],
    status_code=200,
    summary="Stock per variant",
    name="list",
)
async def list_inventory(
    session: SessionDep, _: CanList, q: Annotated[InventoryFilters, Query()]
) -> Page[InventoryItem]:
    items, total = await catalog.list_inventory(
        session, q, q=q.q, low_stock=q.low_stock, product_id=q.product_id
    )
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.patch(
    "/{variant_id}",
    response_model=VariantRead,
    status_code=200,
    summary="Quick edit: set the counted stock",
)
async def update(
    session: SessionDep, user: CanUpdate, audit: AuditDep, variant_id: uuid.UUID, body: StockSet
) -> VariantRead:
    v = await catalog.get_variant(session, variant_id)
    before = {"stock": v.stock, "low_stock_threshold": v.low_stock_threshold}
    v, _ = await stock_service.set_stock(
        session, variant_id, body.stock, user_id=user.id, note=body.note
    )
    if body.low_stock_threshold is not None:
        v.low_stock_threshold = body.low_stock_threshold
    audit.record(
        "variant",
        v.id,
        before=before,
        after={"stock": v.stock, "low_stock_threshold": v.low_stock_threshold},
        sku=v.sku,
        note=body.note,
    )
    return catalog.variant_read(v)


@router.post(
    "/{variant_id}/restock",
    response_model=VariantRead,
    status_code=200,
    summary="Add received stock",
)
async def restock(
    session: SessionDep, user: CanUpdate, audit: AuditDep, variant_id: uuid.UUID, body: Restock
) -> VariantRead:
    v = await catalog.get_variant(session, variant_id)
    before = v.stock
    await stock_service.apply(
        session, [StockChange(v.id, body.quantity)], "restock", user_id=user.id, note=body.note
    )
    audit.record(
        "variant",
        v.id,
        before={"stock": before},
        after={"stock": v.stock},
        sku=v.sku,
        note=body.note,
    )
    return catalog.variant_read(v)


@router.get(
    "/movements",
    response_model=Page[StockMovementRead],
    status_code=200,
    summary="Stock movement history",
    name="list_movements",
)
async def list_movements(
    session: SessionDep, _: CanView, q: Annotated[MovementFilters, Query()]
) -> Page[StockMovementRead]:
    stmt = (
        select(StockMovement, ProductVariant.sku, User.email)
        .join(ProductVariant, col(ProductVariant.id) == col(StockMovement.variant_id))
        .join(User, col(User.id) == col(StockMovement.user_id), isouter=True)
    )
    if q.variant_id:
        stmt = stmt.where(StockMovement.variant_id == q.variant_id)
    if q.reason:
        stmt = stmt.where(StockMovement.reason == q.reason)
    if q.date_from:
        stmt = stmt.where(col(StockMovement.created_at) >= q.date_from)
    if q.date_to:
        stmt = stmt.where(col(StockMovement.created_at) < q.date_to)
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    rows = (
        await session.exec(
            stmt.order_by(col(StockMovement.created_at).desc(), col(StockMovement.id).desc())
            .offset(q.offset)
            .limit(q.page_size)
        )
    ).all()
    items = [
        StockMovementRead.model_validate(m).model_copy(update={"sku": sku, "user_email": email})
        for m, sku, email in rows
    ]
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)
