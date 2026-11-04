"""Admin: store branding (A17, D31). Permission key `branding` (D26)."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.brand import BrandAdminRead, BrandData, BrandVersionRead
from app.services import brand as brand_service

router = APIRouter(prefix="/admin/branding", tags=["admin-branding"])

CanList = Annotated[User, Depends(require_permission("branding", "list"))]
CanView = Annotated[User, Depends(require_permission("branding", "view"))]
CanUpdate = Annotated[User, Depends(require_permission("branding", "update"))]

_errors: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
}


@router.get(
    "",
    response_model=BrandAdminRead,
    status_code=status.HTTP_200_OK,
    summary="Published brand, current draft and defaults",
    responses=_errors,
)
async def get(session: SessionDep, _: CanView) -> BrandAdminRead:
    published = await brand_service.get_published(session)
    draft = await brand_service.get_draft(session)
    return BrandAdminRead(
        published=await brand_service.to_read(session, published),
        draft=await brand_service.to_read(session, draft) if draft else None,
        defaults=BrandData(),
    )


@router.put(
    "/draft",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Save the draft (contrast warnings included, never blocks)",
    responses={**_errors, 422: {"model": ErrorResponse}},
)
async def update(session: SessionDep, user: CanUpdate, body: BrandData) -> BrandVersionRead:
    draft = await brand_service.save_draft(session, body, user)
    return await brand_service.to_read(session, draft)


@router.delete(
    "/draft",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Discard the draft",
    responses=_errors,
)
async def delete(session: SessionDep, _: CanUpdate) -> Response:
    await brand_service.discard_draft(session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/publish",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Publish the draft (refused if contrast fails)",
    responses={**_errors, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def publish(session: SessionDep, user: CanUpdate) -> BrandVersionRead:
    version = await brand_service.publish(session, user)
    return await brand_service.to_read(session, version)


@router.get(
    "/versions",
    response_model=list[BrandVersionRead],
    status_code=status.HTTP_200_OK,
    summary="Published and archived versions, newest first",
    responses=_errors,
    name="list",  # operation id admin-branding_list; the function can't shadow list()
)
async def list_versions(session: SessionDep, _: CanList) -> list[BrandVersionRead]:
    return [await brand_service.to_read(session, v) for v in await brand_service.history(session)]


@router.post(
    "/versions/{version_id}/restore",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Copy an earlier version into the draft",
    responses={**_errors, 404: {"model": ErrorResponse}},
)
async def restore(session: SessionDep, user: CanUpdate, version_id: uuid.UUID) -> BrandVersionRead:
    draft = await brand_service.restore(session, version_id, user)
    return await brand_service.to_read(session, draft)


@router.post(
    "/reset",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Replace the draft with the default brand",
    responses=_errors,
)
async def reset(session: SessionDep, user: CanUpdate) -> BrandVersionRead:
    draft = await brand_service.reset_to_defaults(session, user)
    return await brand_service.to_read(session, draft)
