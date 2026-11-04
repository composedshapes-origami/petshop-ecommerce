"""Admin: Roles, Permissions and the RBAC matrix (A14, D26). SUPERADMIN only."""

import uuid
from typing import Annotated

from fastapi import Depends, Response, status

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_superadmin
from app.models.auth import User
from app.schemas.rbac import PermissionRead, RoleCreate, RoleGrants, RoleRead, RoleUpdate
from app.services import roles as role_service

router = admin_router("", "admin-roles")

CanList = Annotated[User, Depends(require_superadmin("roles", "list"))]
CanView = Annotated[User, Depends(require_superadmin("roles", "view"))]
CanCreate = Annotated[User, Depends(require_superadmin("roles", "create"))]
CanUpdate = Annotated[User, Depends(require_superadmin("roles", "update"))]
CanDelete = Annotated[User, Depends(require_superadmin("roles", "delete"))]


@router.get(
    "/permissions",
    response_model=list[PermissionRead],
    status_code=status.HTTP_200_OK,
    summary="The six actions (read-only, seeded)",
    name="list_permissions",
)
async def list_permissions(session: SessionDep, _: CanList) -> list[PermissionRead]:
    return await role_service.list_permissions(session)


@router.get(
    "/roles", response_model=list[RoleRead], status_code=200, summary="All roles", name="list"
)
async def list_roles(session: SessionDep, _: CanList) -> list[RoleRead]:
    return await role_service.list_roles(session)


@router.post("/roles", response_model=RoleRead, status_code=201, summary="Create a role")
async def create(session: SessionDep, _: CanCreate, audit: AuditDep, body: RoleCreate) -> RoleRead:
    role = await role_service.create_role(session, body)
    audit.record("role", role.id, after=body)
    return await role_service.role_read(session, role)


@router.get("/roles/{role_id}", response_model=RoleRead, status_code=200, summary="One role")
async def get(session: SessionDep, _: CanView, audit: AuditDep, role_id: uuid.UUID) -> RoleRead:
    role = await role_service.get_role(session, role_id)
    audit.record("role", role.id)
    return await role_service.role_read(session, role)


@router.patch("/roles/{role_id}", response_model=RoleRead, status_code=200, summary="Rename a role")
async def update(
    session: SessionDep, _: CanUpdate, audit: AuditDep, role_id: uuid.UUID, body: RoleUpdate
) -> RoleRead:
    role = await role_service.get_role(session, role_id)
    before = {"name": role.name, "description": role.description}
    await role_service.update_role(session, role, body)
    audit.record(
        "role", role.id, before=before, after={"name": role.name, "description": role.description}
    )
    return await role_service.role_read(session, role)


@router.delete("/roles/{role_id}", status_code=204, summary="Delete an unused role")
async def delete(
    session: SessionDep, _: CanDelete, audit: AuditDep, role_id: uuid.UUID
) -> Response:
    role = await role_service.get_role(session, role_id)
    audit.record("role", role.id, before={"name": role.name})
    await role_service.delete_role(session, role)
    return Response(status_code=204)


@router.get(
    "/roles/{role_id}/permissions",
    response_model=RoleGrants,
    status_code=200,
    summary="A role's grants: { action: admin node ids }",
    name="get_grants",
)
async def get_grants(
    session: SessionDep, _: CanView, audit: AuditDep, role_id: uuid.UUID
) -> RoleGrants:
    role = await role_service.get_role(session, role_id)
    audit.record("role_permissions", role.id)
    return await role_service.get_grants(session, role)


@router.put(
    "/roles/{role_id}/permissions",
    response_model=RoleGrants,
    status_code=200,
    summary="Replace a role's grants (usednd-menu RBAC table, actions as columns)",
    name="set_grants",
)
async def set_grants(
    session: SessionDep, _: CanUpdate, audit: AuditDep, role_id: uuid.UUID, body: RoleGrants
) -> RoleGrants:
    role = await role_service.get_role(session, role_id)
    before = await role_service.get_grants(session, role)
    after = await role_service.set_grants(session, role, body)
    audit.record("role_permissions", role.id, before=before, after=after)
    return after
