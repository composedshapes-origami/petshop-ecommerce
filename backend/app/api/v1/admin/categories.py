"""Admin: categories (A2, R3). Permission key `categories`."""

import uuid
from typing import Annotated

from fastapi import Depends, Response

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.catalog import CategoryCreate, CategoryRead, CategoryUpdate
from app.services import catalog

router = admin_router("/categories", "admin-categories")

CanList = Annotated[User, Depends(require_permission("categories", "list"))]
CanView = Annotated[User, Depends(require_permission("categories", "view"))]
CanCreate = Annotated[User, Depends(require_permission("categories", "create"))]
CanUpdate = Annotated[User, Depends(require_permission("categories", "update"))]
CanDelete = Annotated[User, Depends(require_permission("categories", "delete"))]

_SNAP = {
    "name",
    "slug",
    "parent_id",
    "pet_type",
    "position",
    "is_active",
    "seo_title",
    "meta_description",
}


@router.get(
    "", response_model=list[CategoryRead], status_code=200, summary="All categories", name="list"
)
async def list_categories(session: SessionDep, _: CanList) -> list[CategoryRead]:
    return await catalog.list_categories(session)


@router.post("", response_model=CategoryRead, status_code=201, summary="Create a category")
async def create(
    session: SessionDep, _: CanCreate, audit: AuditDep, body: CategoryCreate
) -> CategoryRead:
    c = await catalog.create_category(session, body)
    read = await catalog.category_read(session, c)
    audit.record("category", c.id, after=read.model_dump(mode="json", include=_SNAP))
    return read


@router.get("/{category_id}", response_model=CategoryRead, status_code=200, summary="One category")
async def get(
    session: SessionDep, _: CanView, audit: AuditDep, category_id: uuid.UUID
) -> CategoryRead:
    c = await catalog.get_category(session, category_id)
    audit.record("category", c.id)
    return await catalog.category_read(session, c)


@router.patch(
    "/{category_id}", response_model=CategoryRead, status_code=200, summary="Update a category"
)
async def update(
    session: SessionDep, _: CanUpdate, audit: AuditDep, category_id: uuid.UUID, body: CategoryUpdate
) -> CategoryRead:
    c = await catalog.get_category(session, category_id)
    before = (await catalog.category_read(session, c)).model_dump(mode="json", include=_SNAP)
    await catalog.update_category(session, c, body)
    read = await catalog.category_read(session, c)
    audit.record("category", c.id, before=before, after=read.model_dump(mode="json", include=_SNAP))
    return read


@router.delete("/{category_id}", status_code=204, summary="Delete an empty category")
async def delete(
    session: SessionDep, _: CanDelete, audit: AuditDep, category_id: uuid.UUID
) -> Response:
    c = await catalog.get_category(session, category_id)
    audit.record("category", c.id, before={"name": c.name, "slug": c.slug})
    await catalog.delete_category(session, c)
    return Response(status_code=204)
