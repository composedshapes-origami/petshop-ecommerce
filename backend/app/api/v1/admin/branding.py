"""Admin: store branding (A17, D31). Permission key `branding` (D26)."""

import uuid
from typing import Annotated, Any

from fastapi import Depends, Response, status

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.core.permissions import require_permission
from app.integrations.storage import ObjectStorage, get_storage
from app.models.auth import User
from app.schemas.brand import BrandAdminRead, BrandData, BrandVersionRead
from app.services import brand as brand_service

router = admin_router("/branding", "admin-branding")

CanList = Annotated[User, Depends(require_permission("branding", "list"))]
CanView = Annotated[User, Depends(require_permission("branding", "view"))]
CanUpdate = Annotated[User, Depends(require_permission("branding", "update"))]
StorageDep = Annotated[ObjectStorage, Depends(get_storage)]

_errors: dict[int | str, dict[str, Any]] = {409: {"model": ErrorResponse}}


@router.get(
    "",
    response_model=BrandAdminRead,
    status_code=status.HTTP_200_OK,
    summary="Published brand, current draft and defaults",
    responses=_errors,
)
async def get(session: SessionDep, _: CanView, storage: StorageDep) -> BrandAdminRead:
    published = await brand_service.get_published(session)
    draft = await brand_service.get_draft(session)
    return BrandAdminRead(
        published=await brand_service.to_read(session, storage, published),
        draft=await brand_service.to_read(session, storage, draft) if draft else None,
        defaults=BrandData(),
    )


@router.put(
    "/draft",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Save the draft (contrast warnings included, never blocks)",
    responses={**_errors, 422: {"model": ErrorResponse}},
)
async def update(
    session: SessionDep, user: CanUpdate, audit: AuditDep, storage: StorageDep, body: BrandData
) -> BrandVersionRead:
    current = await brand_service.get_draft(session) or await brand_service.get_published(session)
    before = dict(current.data)
    draft = await brand_service.save_draft(session, body, user)
    audit.record("brand_draft", draft.id, before=before, after=dict(draft.data))
    return await brand_service.to_read(session, storage, draft)


@router.delete(
    "/draft",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Discard the draft",
    responses=_errors,
)
async def delete(session: SessionDep, _: CanUpdate, audit: AuditDep) -> Response:
    draft = await brand_service.get_draft(session)
    audit.record("brand_draft", draft.id if draft else None, discarded=draft is not None)
    await brand_service.discard_draft(session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/publish",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Publish the draft (refused if contrast fails)",
    responses={**_errors, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def publish(
    session: SessionDep, user: CanUpdate, audit: AuditDep, storage: StorageDep
) -> BrandVersionRead:
    before = dict((await brand_service.get_published(session)).data)
    version = await brand_service.publish(session, user)
    audit.record("brand", version.id, before=before, after=dict(version.data), published=True)
    return await brand_service.to_read(session, storage, version)


@router.get(
    "/versions",
    response_model=list[BrandVersionRead],
    status_code=status.HTTP_200_OK,
    summary="Published and archived versions, newest first",
    responses=_errors,
    name="list",  # operation id admin-branding_list; the function can't shadow list()
)
async def list_versions(
    session: SessionDep, _: CanList, storage: StorageDep
) -> list[BrandVersionRead]:
    versions = await brand_service.history(session)
    return [await brand_service.to_read(session, storage, v) for v in versions]


@router.post(
    "/versions/{version_id}/restore",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Copy an earlier version into the draft",
    responses={**_errors, 404: {"model": ErrorResponse}},
)
async def restore(
    session: SessionDep,
    user: CanUpdate,
    audit: AuditDep,
    storage: StorageDep,
    version_id: uuid.UUID,
) -> BrandVersionRead:
    draft = await brand_service.restore(session, version_id, user)
    audit.record("brand_draft", draft.id, restored_from=str(version_id))
    return await brand_service.to_read(session, storage, draft)


@router.post(
    "/reset",
    response_model=BrandVersionRead,
    status_code=status.HTTP_200_OK,
    summary="Replace the draft with the default brand",
    responses=_errors,
)
async def reset(
    session: SessionDep, user: CanUpdate, audit: AuditDep, storage: StorageDep
) -> BrandVersionRead:
    draft = await brand_service.reset_to_defaults(session, user)
    audit.record("brand_draft", draft.id, reset_to_defaults=True)
    return await brand_service.to_read(session, storage, draft)
