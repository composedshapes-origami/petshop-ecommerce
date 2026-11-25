"""Admin: A24 push broadcasts (R27, D46), section `content`.

Compose, preview (in the page), send now or schedule; at most one a day. Switched
off with `PUSH_BROADCASTS_ENABLED=false` (open question 17).
"""

import uuid
from typing import Annotated

from fastapi import Depends, status

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.push import PushBroadcastIn, PushBroadcastList, PushBroadcastRead
from app.services import push_broadcasts as service

router = admin_router("/content/push", "admin-push-broadcasts")

CanList = Annotated[User, Depends(require_permission("content", "list"))]
CanCreate = Annotated[User, Depends(require_permission("content", "create"))]
CanUpdate = Annotated[User, Depends(require_permission("content", "update"))]


@router.get(
    "",
    response_model=PushBroadcastList,
    status_code=status.HTTP_200_OK,
    summary="Broadcasts with their counts, and how many customers would get one",
    name="list",
)
async def list_broadcasts(session: SessionDep, _: CanList) -> PushBroadcastList:
    devices, customers = await service.audience(session)
    return PushBroadcastList(
        items=await service.list_broadcasts(session),
        enabled=service.enabled(),
        audience_devices=devices,
        audience_customers=customers,
    )


@router.post(
    "",
    response_model=PushBroadcastRead,
    status_code=status.HTTP_201_CREATED,
    summary="Send a broadcast now or schedule it (one per WIB day)",
    name="create",
    responses={409: {"model": PushBroadcastRead}},
)
async def create_broadcast(
    session: SessionDep, user: CanCreate, audit: AuditDep, body: PushBroadcastIn
) -> PushBroadcastRead:
    b = await service.create(session, user, body)
    out = service.to_read(b, user.email)
    audit.record(
        "push_broadcast",
        b.id,
        after=out.model_dump(include={"title", "body", "url", "scheduled_at", "status"}),
    )
    return out


@router.post(
    "/{broadcast_id}/cancel",
    response_model=PushBroadcastRead,
    status_code=status.HTTP_200_OK,
    summary="Cancel a scheduled broadcast",
    name="cancel",
)
async def cancel_broadcast(
    broadcast_id: uuid.UUID, session: SessionDep, _: CanUpdate, audit: AuditDep
) -> PushBroadcastRead:
    b = await service.get(session, broadcast_id)
    before = b.status
    b = await service.cancel(session, b)
    audit.record("push_broadcast", b.id, before={"status": before}, after={"status": b.status})
    return service.to_read(b, None)
