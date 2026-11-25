"""Admin: image uploads and the media library (D18, D30).

The permission depends on what the image is for: product photos need
`products.update`, banners/blog/pages need `content.create`, the homepage
hero photo `content.update` (it is saved with the store settings), the brand
needs `branding.update`.
"""

import uuid
from typing import Annotated

from fastapi import Depends, File, Form, Query, Response, UploadFile

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError
from app.core.permissions import Action, AdminUser, has_permission
from app.integrations.storage import ObjectStorage, get_storage
from app.models.content import MediaPurpose
from app.schemas.common import Page, PageParams
from app.schemas.content import Alt, MediaAlt, MediaRead
from app.services import media as media_service

router = admin_router("/media", "admin-media")

StorageDep = Annotated[ObjectStorage, Depends(get_storage)]

_SECTION: dict[str, tuple[str, Action]] = {
    "product": ("products", "update"),
    "banner": ("content", "create"),
    "blog": ("content", "create"),
    "page": ("content", "create"),
    "brand": ("branding", "update"),
    "hero": ("content", "update"),
}


async def _check(session: SessionDep, user: AdminUser, audit: AuditDep, purpose: str) -> None:
    key, action = _SECTION[purpose]
    audit.menu_key, audit.action = key, action
    if not await has_permission(session, user, key, action):
        raise AppError(
            "FORBIDDEN",
            "Anda tidak punya izin untuk tindakan ini.",
            403,
            {"menu": key, "action": action},
        )


class MediaFilters(PageParams):
    purpose: MediaPurpose | None = None


@router.post(
    "", response_model=MediaRead, status_code=201, summary="Upload an image (JPG, PNG, WebP)"
)
async def create(
    session: SessionDep,
    user: AdminUser,
    audit: AuditDep,
    storage: StorageDep,
    file: Annotated[UploadFile, File()],
    purpose: Annotated[MediaPurpose, Form()],
    alt: Annotated[Alt, Form()] = "",
) -> MediaRead:
    await _check(session, user, audit, purpose)
    limit = get_settings().upload_max_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise AppError("FILE_TOO_LARGE", f"Maksimal {limit // (1024 * 1024)} MB.", 413)
    m = await media_service.upload(
        session, storage, data, purpose=purpose, alt=alt, user_id=user.id
    )
    audit.record(
        "media", m.id, purpose=purpose, filename=(file.filename or "")[:120], bytes=len(data)
    )
    return media_service.media_read(m, storage)


@router.get(
    "", response_model=Page[MediaRead], status_code=200, summary="Media library", name="list"
)
async def list_media(
    session: SessionDep,
    _: AdminUser,
    audit: AuditDep,
    storage: StorageDep,
    q: Annotated[MediaFilters, Query()],
) -> Page[MediaRead]:
    audit.menu_key, audit.action = "content", "list"
    rows, total = await media_service.list_media(session, q, q.purpose)
    return Page(
        items=[media_service.media_read(m, storage) for m in rows],
        total=total,
        page=q.page,
        page_size=q.page_size,
    )


@router.patch(
    "/{media_id}", response_model=MediaRead, status_code=200, summary="Change the alt text"
)
async def update(
    session: SessionDep,
    user: AdminUser,
    audit: AuditDep,
    storage: StorageDep,
    media_id: uuid.UUID,
    body: MediaAlt,
) -> MediaRead:
    m = await media_service.get_media(session, media_id)
    await _check(session, user, audit, m.purpose)
    audit.action = "update"
    before = m.alt
    await media_service.set_alt(session, m, body.alt)
    audit.record("media", m.id, before={"alt": before}, after={"alt": m.alt})
    return media_service.media_read(m, storage)


@router.delete("/{media_id}", status_code=204, summary="Delete an unused image")
async def delete(
    session: SessionDep, user: AdminUser, audit: AuditDep, storage: StorageDep, media_id: uuid.UUID
) -> Response:
    m = await media_service.get_media(session, media_id)
    await _check(session, user, audit, m.purpose)
    audit.action = "delete"
    audit.record("media", m.id, purpose=m.purpose)
    await media_service.delete_media(session, storage, m)
    return Response(status_code=204)
