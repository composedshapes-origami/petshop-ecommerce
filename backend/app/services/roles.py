"""Roles and their per-action grants (A14, D26). SUPERADMIN-only at the API."""

import uuid

from sqlalchemy import func
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.admin_sections import RBAC_SECTIONS
from app.core.errors import AppError
from app.models.auth import Role, UserRole
from app.models.base import utcnow
from app.models.rbac import PERMISSION_CODES, MenuNode, Permission, RolePermission
from app.schemas.rbac import PermissionRead, RoleCreate, RoleGrants, RoleRead, RoleUpdate


async def list_permissions(session: AsyncSession) -> list[PermissionRead]:
    rows = (await session.exec(select(Permission).order_by(col(Permission.position)))).all()
    return [PermissionRead(code=r.code, label=r.label, position=r.position) for r in rows]  # pyright: ignore[reportArgumentType]


async def _user_counts(session: AsyncSession) -> dict[uuid.UUID, int]:
    rows = await session.exec(
        select(UserRole.role_id, func.count()).group_by(col(UserRole.role_id))
    )
    return dict(rows.all())


def _read(role: Role, count: int) -> RoleRead:
    return RoleRead(
        id=role.id,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        user_count=count,
        created_at=role.created_at,
    )


async def list_roles(session: AsyncSession) -> list[RoleRead]:
    counts = await _user_counts(session)
    roles = (
        await session.exec(select(Role).order_by(col(Role.is_system).desc(), col(Role.name)))
    ).all()
    return [_read(r, counts.get(r.id, 0)) for r in roles]


async def get_role(session: AsyncSession, role_id: uuid.UUID) -> Role:
    role = await session.get(Role, role_id)
    if role is None:
        raise AppError("NOT_FOUND", "Peran tidak ditemukan.", 404)
    return role


async def role_read(session: AsyncSession, role: Role) -> RoleRead:
    return _read(role, (await _user_counts(session)).get(role.id, 0))


async def _name_taken(session: AsyncSession, name: str, except_id: uuid.UUID | None) -> bool:
    stmt = select(Role.id).where(func.lower(Role.name) == name.lower())
    if except_id:
        stmt = stmt.where(Role.id != except_id)
    return (await session.exec(stmt)).first() is not None


async def create_role(session: AsyncSession, body: RoleCreate) -> Role:
    if await _name_taken(session, body.name, None):
        raise AppError("ROLE_EXISTS", "Nama peran sudah dipakai.", 409)
    role = Role(name=body.name, description=body.description)
    session.add(role)
    await session.flush()
    return role


def _locked(role: Role) -> None:
    if role.is_system:
        raise AppError("ROLE_LOCKED", "Peran sistem tidak bisa diubah atau dihapus.", 409)


async def update_role(session: AsyncSession, role: Role, body: RoleUpdate) -> Role:
    _locked(role)
    if body.name is not None:
        if await _name_taken(session, body.name, role.id):
            raise AppError("ROLE_EXISTS", "Nama peran sudah dipakai.", 409)
        role.name = body.name
    if body.description is not None:
        role.description = body.description
    role.updated_at = utcnow()
    await session.flush()
    return role


async def delete_role(session: AsyncSession, role: Role) -> None:
    _locked(role)
    if (await _user_counts(session)).get(role.id, 0):
        raise AppError("ROLE_IN_USE", "Peran ini masih dipakai staf. Lepaskan dulu dari staf.", 409)
    await session.delete(role)
    await session.flush()


async def grantable_nodes(session: AsyncSession) -> dict[uuid.UUID, str]:
    """Terminal admin-menu nodes that map to an RBAC section: id → section key."""
    rows = await session.exec(
        select(MenuNode.id, MenuNode.permission_key).where(
            MenuNode.menu_key == "admin",
            col(MenuNode.is_parent).is_(False),
            col(MenuNode.permission_key).in_(list(RBAC_SECTIONS)),
        )
    )
    return {node_id: key for node_id, key in rows.all() if key}


async def get_grants(session: AsyncSession, role: Role) -> RoleGrants:
    if role.is_system:
        nodes = list(await grantable_nodes(session))
        return RoleGrants(**{code: nodes for code in PERMISSION_CODES})
    rows = (
        await session.exec(select(RolePermission).where(RolePermission.role_id == role.id))
    ).all()
    out: dict[str, list[uuid.UUID]] = {code: [] for code in PERMISSION_CODES}
    for r in rows:
        out[r.permission_code].append(r.menu_node_id)
    return RoleGrants(**out)  # pyright: ignore[reportArgumentType]


async def set_grants(session: AsyncSession, role: Role, grants: RoleGrants) -> RoleGrants:
    _locked(role)
    allowed = await grantable_nodes(session)
    wanted: dict[str, set[uuid.UUID]] = {
        code: set(getattr(grants, code)) for code in PERMISSION_CODES
    }
    unknown = sorted({str(n) for ids in wanted.values() for n in ids if n not in allowed})
    if unknown:
        raise AppError(
            "INVALID_NODES",
            "Sebagian item bukan menu admin yang bisa diberi izin.",
            422,
            {"nodes": unknown},
        )
    # Any action implies List on the same node (D26).
    for code in PERMISSION_CODES:
        wanted["list"] |= wanted[code]

    await session.exec(delete(RolePermission).where(col(RolePermission.role_id) == role.id))
    for code, ids in wanted.items():
        for node_id in sorted(ids):
            session.add(RolePermission(role_id=role.id, menu_node_id=node_id, permission_code=code))
    await session.flush()
    return RoleGrants(**{code: sorted(ids) for code, ids in wanted.items()})  # pyright: ignore[reportArgumentType]


async def permissions_for_user(
    session: AsyncSession, user_id: uuid.UUID, superadmin: bool
) -> tuple[dict[str, list[str]], list[uuid.UUID]]:
    """(`{section: [actions]}`, list-granted admin node ids) for /auth/me and the sidebar."""
    if superadmin:
        every = await session.exec(
            select(MenuNode.id).where(
                MenuNode.menu_key == "admin", col(MenuNode.is_parent).is_(False)
            )
        )
        everything: dict[str, list[str]] = {key: list(PERMISSION_CODES) for key in RBAC_SECTIONS}
        return everything, list(every.all())
    rows = await session.exec(
        select(MenuNode.id, MenuNode.permission_key, RolePermission.permission_code)
        .join(RolePermission, col(RolePermission.menu_node_id) == col(MenuNode.id))
        .join(UserRole, col(UserRole.role_id) == col(RolePermission.role_id))
        .where(UserRole.user_id == user_id, MenuNode.menu_key == "admin")
    )
    sections: dict[str, set[str]] = {}
    listed: set[uuid.UUID] = set()
    for node_id, key, code in rows.all():
        if key:
            sections.setdefault(key, set()).add(code)
        if code == "list":
            listed.add(node_id)
    order = {c: i for i, c in enumerate(PERMISSION_CODES)}
    return (
        {k: sorted(v, key=order.__getitem__) for k, v in sorted(sections.items())},
        sorted(listed),
    )
