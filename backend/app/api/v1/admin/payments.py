"""Admin: payment monitoring (A5, D8). Permission key `payments`. Read-only."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.common import Page, PageParams
from app.schemas.orders import NotificationRead, PaymentRead
from app.services import payments as payment_service

router = admin_router("/payments", "admin-payments")

CanList = Annotated[User, Depends(require_permission("payments", "list"))]
CanView = Annotated[User, Depends(require_permission("payments", "view"))]


class PaymentFilters(PageParams):
    q: str | None = None
    status: str | None = None
    method: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


class NotificationFilters(PageParams):
    q: str | None = None
    result: str | None = None
    signature_valid: bool | None = None


class PaymentDetail(BaseModel):
    payment: PaymentRead
    notifications: list[NotificationRead]


@router.get(
    "",
    response_model=Page[PaymentRead],
    status_code=200,
    summary="Midtrans transactions",
    name="list",
)
async def list_payments(
    session: SessionDep, _: CanList, q: Annotated[PaymentFilters, Query()]
) -> Page[PaymentRead]:
    items, total = await payment_service.list_payments(
        session,
        q,
        q=q.q,
        status=q.status,
        method=q.method,
        date_from=q.date_from,
        date_to=q.date_to,
    )
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.get(
    "/notifications",
    response_model=Page[NotificationRead],
    status_code=200,
    summary="Raw webhook log: signature failures, duplicates",
    name="list_notifications",
)
async def list_notifications(
    session: SessionDep, _: CanList, q: Annotated[NotificationFilters, Query()]
) -> Page[NotificationRead]:
    items, total = await payment_service.list_notifications(
        session, q, result=q.result, signature_valid=q.signature_valid, q=q.q
    )
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.get(
    "/{payment_id}",
    response_model=PaymentDetail,
    status_code=200,
    summary="One payment and its notifications",
)
async def get(
    session: SessionDep, _: CanView, audit: AuditDep, payment_id: uuid.UUID
) -> PaymentDetail:
    payment, notes = await payment_service.get_payment(session, payment_id)
    audit.record("payment", payment.id, order_number=payment.order_number)
    return PaymentDetail(payment=payment, notifications=notes)
