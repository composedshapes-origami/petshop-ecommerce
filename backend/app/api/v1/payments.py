"""Midtrans HTTP notification (R15, D8), the expiry job (D9) and, in local runs, test payments.

The notification is server-to-server: Midtrans can't send our `Origin`, so the
path is exempt from the Origin check (D30) and trusted only through its
`signature_key` plus a Status API re-check. Register the URL in the Midtrans
dashboard as `https://<shop domain>/api/v1/payments/midtrans/notification`,
through the shop's own domain so the frontend's /api proxy wakes a sleeping
backend on Render (D34).
"""

import hmac
import logging
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, Response, status
from pydantic import BaseModel

from app.core.auth import CurrentUser
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError, ErrorResponse
from app.integrations.midtrans import PaymentGateway, get_payment_gateway
from app.schemas.cart import CustomerOrderRead, JobResult, SimulatePaymentIn
from app.services import checkout as checkout_service
from app.services import payment_status

log = logging.getLogger(__name__)

router = APIRouter(tags=["payments"])

MIDTRANS_NOTIFICATION = "/payments/midtrans/notification"
EXPIRE_JOB = "/jobs/expire-orders"
GatewayDep = Annotated[PaymentGateway, Depends(get_payment_gateway)]


class NotificationAck(BaseModel):
    ok: bool


@router.post(
    MIDTRANS_NOTIFICATION,
    response_model=NotificationAck,
    status_code=status.HTTP_200_OK,
    summary="Midtrans HTTP notification (signature-checked, re-checked with the Status API)",
    responses={401: {"model": NotificationAck}, 503: {"model": NotificationAck}},
)
async def midtrans_notification(
    request: Request, response: Response, session: SessionDep, gateway: GatewayDep
) -> NotificationAck:
    try:
        payload: Any = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise AppError("VALIDATION_ERROR", "Expected a JSON object.", 422)
    body: dict[str, Any] = payload  # pyright: ignore[reportUnknownVariableType]
    response.status_code = await payment_status.handle_notification(session, gateway, body)
    return NotificationAck(ok=response.status_code == 200)


def _verify_jobs(authorization: Annotated[str | None, Header()] = None) -> None:
    secret = get_settings().jobs_secret
    if not secret:
        raise AppError("JOBS_NOT_CONFIGURED", "JOBS_SECRET is not set.", 503)
    expected = f"Bearer {secret}".encode()
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected):
        raise AppError("UNAUTHORIZED", "Invalid job credentials.", 401)


@router.post(
    EXPIRE_JOB,
    response_model=JobResult,
    status_code=status.HTTP_200_OK,
    summary="Expire unpaid orders past their window (D9 backstop, for an outside scheduler)",
    dependencies=[Depends(_verify_jobs)],
    responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def expire_orders(session: SessionDep, gateway: GatewayDep) -> JobResult:
    return await payment_status.expire_due(session, gateway, limit=100)


@router.post(
    "/dev/orders/{order_id}/simulate-payment",
    response_model=CustomerOrderRead,
    status_code=status.HTTP_200_OK,
    summary="Local runs only: pretend Midtrans reported a payment (PAYMENT_GATEWAY=fake)",
    responses={404: {"model": ErrorResponse}},
)
async def simulate_payment(
    order_id: uuid.UUID,
    body: SimulatePaymentIn,
    user: CurrentUser,
    session: SessionDep,
    gateway: GatewayDep,
) -> CustomerOrderRead:
    from app.integrations.midtrans.fake import FakePaymentGateway

    if get_settings().is_production or not isinstance(gateway, FakePaymentGateway):
        raise AppError("NOT_FOUND", "Not found.", 404)
    order = await checkout_service.get_own_order(session, user.id, order_id)
    notification = gateway.set(order.number, f"{order.total}.00", body.status, body.payment_type)
    await session.commit()
    # The same path a real notification takes: signature, Status API, apply.
    await payment_status.handle_notification(session, gateway, notification)
    order = await checkout_service.get_own_order(session, user.id, order_id)
    await session.refresh(order)
    return await checkout_service.customer_order(session, order)
