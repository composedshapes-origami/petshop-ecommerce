"""KiriminAja webhook receiver (D10).

KiriminAja POSTs shipment events here with `Authorization: Bearer <our API key>`.
The URL is registered once per account (set_callback). It can't send our
`Origin`, so it's exempt from the Origin check (D30) and authenticates with
the key instead. Events are only logged for now; M4 applies them to orders
after re-checking each one with the tracking API.
"""

import hmac
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError
from app.models.shipping import ShippingNotification

log = logging.getLogger(__name__)

router = APIRouter(prefix="/shipping", tags=["shipping"])

KIRIMINAJA_WEBHOOK = "/kiriminaja/webhook"


class KiriminAjaEvent(BaseModel):
    """An express or instant shipment event. Unknown fields are kept as sent."""

    model_config = ConfigDict(extra="allow")

    method: str = Field(max_length=40)
    data: list[dict[str, Any]] = Field(default_factory=lambda: [])
    packages: list[dict[str, Any]] = Field(default_factory=lambda: [])


class WebhookAck(BaseModel):
    status: bool = True


def verify_kiriminaja(authorization: Annotated[str | None, Header()] = None) -> None:
    """Runs before the body is validated, so a caller without the key learns nothing about it."""
    key = get_settings().kiriminaja_api_key
    if not key:
        raise AppError("SHIPPING_NOT_CONFIGURED", "KiriminAja is not configured.", 503)
    expected = f"Bearer {key}".encode()
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected):
        raise AppError("INVALID_WEBHOOK_AUTH", "Invalid webhook credentials.", 401)


def _values(event: KiriminAjaEvent, field: str) -> list[str]:
    found: list[str] = []
    for row in [*event.data, *event.packages]:
        value = row.get(field)
        if isinstance(value, str) and value and value[:40] not in found:
            found.append(value[:40])
    return found


@router.get(
    KIRIMINAJA_WEBHOOK,
    response_model=WebhookAck,
    status_code=status.HTTP_200_OK,
    summary="Reachability check for the KiriminAja callback URL",
)
async def kiriminaja_webhook_check() -> WebhookAck:
    return WebhookAck()


@router.post(
    KIRIMINAJA_WEBHOOK,
    response_model=WebhookAck,
    status_code=status.HTTP_200_OK,
    summary="KiriminAja shipment event (logged; applied to orders in M4)",
    dependencies=[Depends(verify_kiriminaja)],
)
async def kiriminaja_webhook(session: SessionDep, event: KiriminAjaEvent) -> WebhookAck:
    row = ShippingNotification(
        event=event.method,
        order_ids=_values(event, "order_id"),
        awbs=_values(event, "awb"),
        payload=event.model_dump(mode="json"),
    )
    session.add(row)
    await session.commit()
    # No payload in the log: it holds customer names, phones and addresses.
    log.info("kiriminaja webhook %s for %d order(s)", event.method, len(row.order_ids))
    return WebhookAck()
