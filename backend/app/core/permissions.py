"""Admin access checks (D20, D25, D26).

Order of checks for every admin route:
1. logged in (401),
2. `require_admin`: the user is active staff, or holds `superadmin` (404 for
   customers, so /admin doesn't advertise itself; 403 for suspended staff),
3. `require_permission(key, action)`: a role grants that action on an admin
   menu node mapped to `key`, or `require_superadmin` for the hard-coded
   sections (users, roles, activity).

Every check records itself on the request's `Audit` (D27).
"""

from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi import Depends
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.admin_sections import RBAC_SECTIONS, SUPERADMIN_SECTIONS
from app.core.audit import AuditDep
from app.core.auth import CurrentUser, TokenScope
from app.core.db import SessionDep
from app.core.errors import AppError
from app.models.auth import SUPERADMIN_ROLE, User, UserRole
from app.models.rbac import MenuNode, RolePermission
from app.services.auth import role_names

Action = Literal["list", "view", "create", "update", "delete", "export"]


def _not_found() -> AppError:
    return AppError("NOT_FOUND", "Halaman tidak ditemukan.", 404)


async def require_admin(
    session: SessionDep, user: CurrentUser, audit: AuditDep, scope: TokenScope
) -> User:
    roles = await role_names(session, user.id)
    audit.set_user(user, roles)
    if SUPERADMIN_ROLE not in roles and user.staff_status == "none":
        raise _not_found()
    if scope != "admin":
        # Staff who logged in on the shop's /masuk: the admin needs its own login (D25).
        raise AppError("ADMIN_LOGIN_REQUIRED", "Silakan masuk di halaman admin.", 403)
    if SUPERADMIN_ROLE in roles:
        return user
    if user.staff_status == "suspended":
        raise AppError("STAFF_SUSPENDED", "Akses admin Anda sedang dinonaktifkan.", 403)
    if user.staff_status != "active" or not roles:
        raise _not_found()
    return user


AdminUser = Annotated[User, Depends(require_admin)]


async def is_superadmin(session: AsyncSession, user: User) -> bool:
    return SUPERADMIN_ROLE in await role_names(session, user.id)


async def has_permission(session: AsyncSession, user: User, menu_key: str, action: Action) -> bool:
    if await is_superadmin(session, user):
        return True
    stmt = (
        select(RolePermission.role_id)
        .join(MenuNode, col(MenuNode.id) == col(RolePermission.menu_node_id))
        .join(UserRole, col(UserRole.role_id) == col(RolePermission.role_id))
        .where(
            UserRole.user_id == user.id,
            MenuNode.menu_key == "admin",
            MenuNode.permission_key == menu_key,
            RolePermission.permission_code == action,
        )
        .limit(1)
    )
    return (await session.exec(stmt)).first() is not None


def require_permission(menu_key: str, action: Action) -> Callable[..., Awaitable[User]]:
    if menu_key not in RBAC_SECTIONS:
        raise ValueError(f"unknown RBAC section {menu_key!r}")  # programming error

    async def dependency(session: SessionDep, user: AdminUser, audit: AuditDep) -> User:
        audit.menu_key, audit.action = menu_key, action
        if not await has_permission(session, user, menu_key, action):
            raise AppError(
                "FORBIDDEN",
                "Anda tidak punya izin untuk tindakan ini.",
                403,
                {"menu": menu_key, "action": action},
            )
        return user

    dependency.__name__ = f"require_{menu_key}_{action}"
    return dependency


def require_superadmin(section: str, action: Action) -> Callable[..., Awaitable[User]]:
    if section not in SUPERADMIN_SECTIONS:
        raise ValueError(f"unknown superadmin section {section!r}")

    async def dependency(user: AdminUser, audit: AuditDep) -> User:
        audit.menu_key, audit.action = section, action
        if SUPERADMIN_ROLE not in audit.role_names:
            raise AppError(
                "SUPERADMIN_ONLY",
                "Hanya SUPERADMIN yang bisa melakukan ini.",
                403,
                {"menu": section, "action": action},
            )
        return user

    dependency.__name__ = f"require_superadmin_{section}_{action}"
    return dependency
