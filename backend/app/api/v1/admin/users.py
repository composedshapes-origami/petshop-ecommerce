"""Admin: staff management (A15, D25). SUPERADMIN only."""

import uuid
from typing import Annotated

from fastapi import Depends, Response

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.permissions import require_superadmin
from app.integrations.email import EmailSender, get_email_sender, staff_added_email
from app.models.auth import User
from app.schemas.rbac import StaffCreate, StaffRead, StaffUpdate
from app.services import brand as brand_service
from app.services import staff as staff_service

router = admin_router("/users", "admin-users")

CanList = Annotated[User, Depends(require_superadmin("users", "list"))]
CanView = Annotated[User, Depends(require_superadmin("users", "view"))]
CanCreate = Annotated[User, Depends(require_superadmin("users", "create"))]
CanUpdate = Annotated[User, Depends(require_superadmin("users", "update"))]
CanDelete = Annotated[User, Depends(require_superadmin("users", "delete"))]


def _snapshot(s: StaffRead) -> dict[str, object]:
    return {
        "name": s.name,
        "staff_status": s.staff_status,
        "roles": sorted(r.name for r in s.roles),
    }


@router.get("", response_model=list[StaffRead], status_code=200, summary="All staff", name="list")
async def list_staff(session: SessionDep, _: CanList) -> list[StaffRead]:
    return await staff_service.list_staff(session)


@router.post("", response_model=StaffRead, status_code=201, summary="Add a staff member by email")
async def create(
    session: SessionDep,
    _: CanCreate,
    audit: AuditDep,
    body: StaffCreate,
    mailer: Annotated[EmailSender, Depends(get_email_sender)],
) -> StaffRead:
    user, created = await staff_service.add_staff(session, body)
    read = await staff_service.staff_read(session, user)
    audit.record("staff", user.id, after=_snapshot(read), email=user.email, new_user=created)
    published = await brand_service.get_published(session)
    store = str(published.data.get("store_name", "Petshop"))
    login_url = f"{get_settings().app_url.rstrip('/')}/masuk?next=/admin"
    try:
        await mailer.send(staff_added_email(user.email, user.name or user.email, store, login_url))
    except OSError:
        audit.details = {**(audit.details or {}), "notice_email": "failed"}
    return read


@router.get("/{user_id}", response_model=StaffRead, status_code=200, summary="One staff member")
async def get(session: SessionDep, _: CanView, audit: AuditDep, user_id: uuid.UUID) -> StaffRead:
    user = await staff_service.get_staff(session, user_id)
    audit.record("staff", user.id)
    return await staff_service.staff_read(session, user)


@router.patch(
    "/{user_id}", response_model=StaffRead, status_code=200, summary="Rename, change roles, suspend"
)
async def update(
    session: SessionDep, actor: CanUpdate, audit: AuditDep, user_id: uuid.UUID, body: StaffUpdate
) -> StaffRead:
    target = await staff_service.get_staff(session, user_id)
    before = _snapshot(await staff_service.staff_read(session, target))
    await staff_service.update_staff(session, actor, target, body)
    after = await staff_service.staff_read(session, target)
    audit.record("staff", target.id, before=before, after=_snapshot(after))
    return after


@router.delete("/{user_id}", status_code=204, summary="Remove staff access (the account stays)")
async def delete(
    session: SessionDep, actor: CanDelete, audit: AuditDep, user_id: uuid.UUID
) -> Response:
    target = await staff_service.get_staff(session, user_id)
    before = _snapshot(await staff_service.staff_read(session, target))
    await staff_service.remove_staff(session, actor, target)
    audit.record("staff", target.id, before=before, after={"staff_status": "none", "roles": []})
    return Response(status_code=204)
