"""Admin: discounts & vouchers (A7, R14). Permission key `vouchers`."""

import uuid
from typing import Annotated

from fastapi import Depends, Query, Response

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.common import Page, PageParams
from app.schemas.vouchers import (
    VoucherCreate,
    VoucherRead,
    VoucherSetActive,
    VoucherStats,
    VoucherStatus,
    VoucherUpdate,
)
from app.services import vouchers as voucher_service

router = admin_router("/vouchers", "admin-vouchers")

CanList = Annotated[User, Depends(require_permission("vouchers", "list"))]
CanView = Annotated[User, Depends(require_permission("vouchers", "view"))]
CanCreate = Annotated[User, Depends(require_permission("vouchers", "create"))]
CanUpdate = Annotated[User, Depends(require_permission("vouchers", "update"))]
CanDelete = Annotated[User, Depends(require_permission("vouchers", "delete"))]


class VoucherFilters(PageParams):
    q: str | None = None
    status: VoucherStatus | None = None


@router.get(
    "", response_model=Page[VoucherRead], status_code=200, summary="Search vouchers", name="list"
)
async def list_vouchers(
    session: SessionDep, _: CanList, q: Annotated[VoucherFilters, Query()]
) -> Page[VoucherRead]:
    items, total = await voucher_service.list_vouchers(session, q, q=q.q, status=q.status)
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.post("", response_model=VoucherRead, status_code=201, summary="Create a voucher")
async def create(
    session: SessionDep, _: CanCreate, audit: AuditDep, body: VoucherCreate
) -> VoucherRead:
    v = await voucher_service.create_voucher(session, body)
    audit.record("voucher", v.id, after=await voucher_service.snapshot(session, v))
    return await voucher_service.voucher_read(session, v)


@router.get("/{voucher_id}", response_model=VoucherRead, status_code=200, summary="One voucher")
async def get(
    session: SessionDep, _: CanView, audit: AuditDep, voucher_id: uuid.UUID
) -> VoucherRead:
    v = await voucher_service.get_voucher(session, voucher_id)
    audit.record("voucher", v.id)
    return await voucher_service.voucher_read(session, v)


@router.put(
    "/{voucher_id}",
    response_model=VoucherRead,
    status_code=200,
    summary="Replace a voucher's rules",
)
async def update(
    session: SessionDep, _: CanUpdate, audit: AuditDep, voucher_id: uuid.UUID, body: VoucherUpdate
) -> VoucherRead:
    v = await voucher_service.get_voucher(session, voucher_id)
    before = await voucher_service.snapshot(session, v)
    await voucher_service.update_voucher(session, v, body)
    audit.record("voucher", v.id, before=before, after=await voucher_service.snapshot(session, v))
    return await voucher_service.voucher_read(session, v)


@router.patch(
    "/{voucher_id}/active",
    response_model=VoucherRead,
    status_code=200,
    summary="Turn on or off",
    name="set_active",
)
async def set_active(
    session: SessionDep,
    _: CanUpdate,
    audit: AuditDep,
    voucher_id: uuid.UUID,
    body: VoucherSetActive,
) -> VoucherRead:
    v = await voucher_service.get_voucher(session, voucher_id)
    before = v.is_active
    await voucher_service.set_active(session, v, body.is_active)
    audit.record("voucher", v.id, before={"is_active": before}, after={"is_active": v.is_active})
    return await voucher_service.voucher_read(session, v)


@router.delete("/{voucher_id}", status_code=204, summary="Delete an unused voucher")
async def delete(
    session: SessionDep, _: CanDelete, audit: AuditDep, voucher_id: uuid.UUID
) -> Response:
    v = await voucher_service.get_voucher(session, voucher_id)
    audit.record("voucher", v.id, before={"code": v.code})
    await voucher_service.delete_voucher(session, v)
    return Response(status_code=204)


@router.get(
    "/{voucher_id}/stats", response_model=VoucherStats, status_code=200, summary="Usage stats"
)
async def get_stats(
    session: SessionDep, _: CanView, audit: AuditDep, voucher_id: uuid.UUID
) -> VoucherStats:
    v = await voucher_service.get_voucher(session, voucher_id)
    audit.record("voucher", v.id, stats=True)
    return await voucher_service.stats(session, v)
