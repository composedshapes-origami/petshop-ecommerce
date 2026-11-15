"""Admin: orders (A4, R17, R18). Permission key `orders`."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.models.orders import OrderStatus, ShippingTier
from app.schemas.common import Page, PageParams
from app.schemas.orders import (
    AdminNoteBody,
    CancelBody,
    OrderItemRead,
    OrderListItem,
    OrderRead,
    OrderSort,
    PackingSlip,
    RefundBody,
    ShipBody,
    StatusChange,
)
from app.services import brand as brand_service
from app.services import orders as order_service

router = admin_router("/orders", "admin-orders")

CanList = Annotated[User, Depends(require_permission("orders", "list"))]
CanView = Annotated[User, Depends(require_permission("orders", "view"))]
CanUpdate = Annotated[User, Depends(require_permission("orders", "update"))]


class OrderFilters(PageParams):
    q: str | None = None
    status: OrderStatus | None = None
    payment_method: str | None = None
    shipping_tier: ShippingTier | None = None
    date_from: datetime | None = None
    """UTC; the UI converts its WIB date picker (N7)."""
    date_to: datetime | None = None
    sort: OrderSort = "newest"

    def filters(self) -> dict[str, object]:
        out: dict[str, object] = self.model_dump(exclude={"page", "page_size", "sort"})
        out["user_id"] = None
        return out


@router.get(
    "", response_model=Page[OrderListItem], status_code=200, summary="Search orders", name="list"
)
async def list_orders(
    session: SessionDep, _: CanList, q: Annotated[OrderFilters, Query()]
) -> Page[OrderListItem]:
    items, total = await order_service.list_orders(session, q, sort=q.sort, **q.filters())
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.get(
    "/{order_id}",
    response_model=OrderRead,
    status_code=200,
    summary="One order with items and history",
)
async def get(session: SessionDep, _: CanView, audit: AuditDep, order_id: uuid.UUID) -> OrderRead:
    order = await order_service.get_order(session, order_id)
    audit.record("order", order.id, number=order.number)
    return await order_service.order_read(session, order)


@router.patch(
    "/{order_id}/status",
    response_model=OrderRead,
    status_code=200,
    summary="processing / delivered / completed",
    name="set_status",
)
async def set_status(
    session: SessionDep, user: CanUpdate, audit: AuditDep, order_id: uuid.UUID, body: StatusChange
) -> OrderRead:
    order = await order_service.get_order(session, order_id, lock=True)
    before = order_service.order_snapshot(order)
    await order_service.set_status(session, order, body.to, user.id, body.note)
    audit.record(
        "order",
        order.id,
        before=before,
        after=order_service.order_snapshot(order),
        number=order.number,
    )
    return await order_service.order_read(session, order)


@router.post(
    "/{order_id}/ship",
    response_model=OrderRead,
    status_code=200,
    summary="Enter the resi and mark shipped",
)
async def ship(
    session: SessionDep, user: CanUpdate, audit: AuditDep, order_id: uuid.UUID, body: ShipBody
) -> OrderRead:
    order = await order_service.get_order(session, order_id, lock=True)
    before = order_service.order_snapshot(order)
    await order_service.ship(session, order, body.resi, body.courier_code, user.id, body.note)
    audit.record(
        "order",
        order.id,
        before=before,
        after=order_service.order_snapshot(order),
        number=order.number,
    )
    return await order_service.order_read(session, order)


@router.patch(
    "/{order_id}/resi",
    response_model=OrderRead,
    status_code=200,
    summary="Correct the resi",
    name="update_resi",
)
async def update_resi(
    session: SessionDep, _: CanUpdate, audit: AuditDep, order_id: uuid.UUID, body: ShipBody
) -> OrderRead:
    order = await order_service.get_order(session, order_id, lock=True)
    before = order_service.order_snapshot(order)
    await order_service.update_resi(session, order, body.resi, body.courier_code)
    audit.record(
        "order",
        order.id,
        before=before,
        after=order_service.order_snapshot(order),
        number=order.number,
    )
    return await order_service.order_read(session, order)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderRead,
    status_code=200,
    summary="Cancel an unpaid order",
)
async def cancel(
    session: SessionDep, user: CanUpdate, audit: AuditDep, order_id: uuid.UUID, body: CancelBody
) -> OrderRead:
    order = await order_service.get_order(session, order_id, lock=True)
    before = order_service.order_snapshot(order)
    await order_service.cancel(session, order, user.id, body.reason)
    audit.record(
        "order",
        order.id,
        before=before,
        after=order_service.order_snapshot(order),
        number=order.number,
        reason=body.reason,
    )
    return await order_service.order_read(session, order)


@router.post(
    "/{order_id}/refund",
    response_model=OrderRead,
    status_code=200,
    summary="Mark refunded (done in Midtrans)",
)
async def refund(
    session: SessionDep, user: CanUpdate, audit: AuditDep, order_id: uuid.UUID, body: RefundBody
) -> OrderRead:
    order = await order_service.get_order(session, order_id, lock=True)
    before = order_service.order_snapshot(order)
    await order_service.refund(session, order, user.id, body.note, body.restock)
    audit.record(
        "order",
        order.id,
        before=before,
        after=order_service.order_snapshot(order),
        number=order.number,
        note=body.note,
        restock=body.restock,
        amount=order.total,
    )
    return await order_service.order_read(session, order)


@router.patch(
    "/{order_id}/admin-note",
    response_model=OrderRead,
    status_code=200,
    summary="Internal note",
    name="set_admin_note",
)
async def set_admin_note(
    session: SessionDep, _: CanUpdate, audit: AuditDep, order_id: uuid.UUID, body: AdminNoteBody
) -> OrderRead:
    order = await order_service.get_order(session, order_id)
    before = order_service.order_snapshot(order)
    await order_service.set_admin_note(session, order, body.admin_note)
    audit.record("order", order.id, before=before, after=order_service.order_snapshot(order))
    return await order_service.order_read(session, order)


@router.get(
    "/{order_id}/packing-slip",
    response_model=PackingSlip,
    status_code=200,
    summary="Data for the packing slip and label",
    name="packing_slip",
)
async def packing_slip(
    session: SessionDep, _: CanView, audit: AuditDep, order_id: uuid.UUID
) -> PackingSlip:
    order = await order_service.get_order(session, order_id)
    read = await order_service.order_read(session, order)
    brand = await brand_service.get_published(session)
    audit.record("order", order.id, packing_slip=True)
    return PackingSlip(
        number=order.number,
        created_at=order.created_at,
        store_name=str(brand.data.get("store_name", "Petshop")),
        ship_to=order.shipping_address,
        courier_code=order.courier_code,
        courier_service=order.courier_service,
        courier_service_name=order.courier_service_name,
        resi=order.resi,
        weight_grams=order.weight_grams,
        items=[OrderItemRead.model_validate(i) for i in read.items],
        customer_note=order.customer_note,
    )
