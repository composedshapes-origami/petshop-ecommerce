"""Push notifications for the logged-in user's own devices (R27, D46).

Writes are Origin-checked (OriginCheckMiddleware) and rate-limited (`push` rule in
core/limits.py), and need a login. Staff categories (`audience: staff`) also need
an admin session and are limited to the sections the person can List.
"""

import uuid

from fastapi import APIRouter, status

from app.core.auth import CurrentUser, TokenScope
from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.schemas.push import PushConfig, PushDeviceRead, PushEndpointIn, PushSubscriptionIn
from app.services import push_devices

router = APIRouter(prefix="/push", tags=["push"])

_errors: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.get(
    "/config",
    response_model=PushConfig,
    status_code=status.HTTP_200_OK,
    summary="Is push on, the VAPID public key and the customer categories",
)
async def get_config() -> PushConfig:
    return push_devices.config()


@router.get(
    "/subscriptions",
    response_model=list[PushDeviceRead],
    status_code=status.HTTP_200_OK,
    summary="My devices that receive push notifications",
    responses=_errors,  # pyright: ignore[reportArgumentType]
)
async def list_subscriptions(user: CurrentUser, session: SessionDep) -> list[PushDeviceRead]:
    return await push_devices.list_devices(session, user.id)


@router.post(
    "/subscriptions",
    response_model=PushDeviceRead,
    status_code=status.HTTP_200_OK,
    summary="Turn push on for this device, or change its categories",
    responses=_errors,  # pyright: ignore[reportArgumentType]
)
async def save_subscription(
    body: PushSubscriptionIn, user: CurrentUser, scope: TokenScope, session: SessionDep
) -> PushDeviceRead:
    row = await push_devices.save(session, user, scope, body)
    return push_devices.device_read(row)


@router.delete(
    "/subscriptions",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Turn push off for this device (by its endpoint)",
    responses=_errors,  # pyright: ignore[reportArgumentType]
)
async def delete_subscription(body: PushEndpointIn, user: CurrentUser, session: SessionDep) -> None:
    await push_devices.remove_endpoint(session, user.id, body.endpoint)


@router.delete(
    "/subscriptions/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove one of my devices",
    responses={**_errors, 404: {"model": ErrorResponse}},  # pyright: ignore[reportArgumentType]
)
async def delete_device(device_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    await push_devices.remove_device(session, user.id, device_id)
