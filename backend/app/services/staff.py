"""Staff management (A15, D25). SUPERADMIN-only at the API.

Nobody registers for the admin: a SUPERADMIN adds staff by email and roles.
Guards: you can't suspend, remove or demote yourself, and at least one
active SUPERADMIN always remains.
"""

import uuid

from sqlalchemy import func, or_, update
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.core.security import normalize_email
from app.models.auth import SUPERADMIN_ROLE, RefreshToken, Role, User, UserRole
from app.models.base import utcnow
from app.schemas.rbac import StaffCreate, StaffRead, StaffRoleRead, StaffUpdate


async def _roles_of(
    session: AsyncSession, user_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[Role]]:
    if not user_ids:
        return {}
    rows = await session.exec(
        select(UserRole.user_id, Role)
        .join(Role, col(Role.id) == col(UserRole.role_id))
        .where(col(UserRole.user_id).in_(user_ids))
        .order_by(col(Role.name))
    )
    out: dict[uuid.UUID, list[Role]] = {}
    for uid, role in rows.all():
        out.setdefault(uid, []).append(role)
    return out


def _read(user: User, roles: list[Role]) -> StaffRead:
    return StaffRead(
        id=user.id,
        email=user.email,
        name=user.name,
        staff_status=user.staff_status,
        roles=[StaffRoleRead(id=r.id, name=r.name) for r in roles],
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


async def list_staff(session: AsyncSession) -> list[StaffRead]:
    with_roles = select(UserRole.user_id)
    users = (
        await session.exec(
            select(User)
            .where(or_(col(User.staff_status) != "none", col(User.id).in_(with_roles)))
            .order_by(col(User.email))
        )
    ).all()
    roles = await _roles_of(session, [u.id for u in users])
    return [_read(u, roles.get(u.id, [])) for u in users]


async def staff_read(session: AsyncSession, user: User) -> StaffRead:
    return _read(user, (await _roles_of(session, [user.id])).get(user.id, []))


async def get_staff(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None or (user.staff_status == "none" and not await _roles_of(session, [user_id])):
        raise AppError("NOT_FOUND", "Staf tidak ditemukan.", 404)
    return user


async def _load_roles(session: AsyncSession, role_ids: list[uuid.UUID]) -> list[Role]:
    roles = (await session.exec(select(Role).where(col(Role.id).in_(role_ids)))).all()
    if len(roles) != len(set(role_ids)):
        raise AppError("NOT_FOUND", "Sebagian peran tidak ditemukan.", 404)
    return list(roles)


async def _active_superadmins(session: AsyncSession, excluding: uuid.UUID | None) -> int:
    stmt = (
        select(func.count())
        .select_from(User)
        .join(UserRole, col(UserRole.user_id) == col(User.id))
        .join(Role, col(Role.id) == col(UserRole.role_id))
        .where(Role.name == SUPERADMIN_ROLE, User.staff_status == "active", User.is_active)
    )
    if excluding:
        stmt = stmt.where(User.id != excluding)
    return (await session.exec(stmt)).one()


async def _set_roles(session: AsyncSession, user: User, roles: list[Role]) -> None:
    await session.exec(delete(UserRole).where(col(UserRole.user_id) == user.id))
    for role in roles:
        session.add(UserRole(user_id=user.id, role_id=role.id))


async def _revoke_sessions(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(RefreshToken)
        .where(col(RefreshToken.user_id) == user_id, col(RefreshToken.revoked_at).is_(None))
        .values(revoked_at=utcnow())
    )


async def _is_superadmin(session: AsyncSession, user_id: uuid.UUID) -> bool:
    roles = (await _roles_of(session, [user_id])).get(user_id, [])
    return any(r.name == SUPERADMIN_ROLE for r in roles)


async def _guard_last_superadmin(session: AsyncSession, target: User) -> None:
    if await _is_superadmin(session, target.id) and not await _active_superadmins(
        session, excluding=target.id
    ):
        raise AppError("LAST_SUPERADMIN", "Harus selalu ada minimal satu SUPERADMIN aktif.", 409)


def _not_self(actor: User, target: User) -> None:
    if actor.id == target.id:
        raise AppError(
            "CANNOT_CHANGE_SELF",
            "Anda tidak bisa menonaktifkan, menghapus, atau mengubah peran akun sendiri.",
            409,
        )


async def add_staff(session: AsyncSession, body: StaffCreate) -> tuple[User, bool]:
    """Returns (user, created_user). Reuses an existing customer account (D25)."""
    email = normalize_email(str(body.email))
    roles = await _load_roles(session, body.role_ids)
    user = (await session.exec(select(User).where(User.email == email))).first()
    created = user is None
    if user is None:
        user = User(email=email, name=body.name)
        session.add(user)
        await session.flush()
    elif user.staff_status == "active":
        raise AppError("STAFF_EXISTS", "Email ini sudah terdaftar sebagai staf.", 409)
    user.name = body.name
    user.staff_status = "active"
    user.updated_at = utcnow()
    await _set_roles(session, user, roles)
    await session.flush()
    return user, created


async def update_staff(session: AsyncSession, actor: User, target: User, body: StaffUpdate) -> User:
    if body.role_ids is not None or body.staff_status is not None:
        _not_self(actor, target)
    if body.name is not None:
        target.name = body.name
    if body.role_ids is not None:
        roles = await _load_roles(session, body.role_ids)
        if not any(r.name == SUPERADMIN_ROLE for r in roles):
            await _guard_last_superadmin(session, target)
        await _set_roles(session, target, roles)
    if body.staff_status is not None and body.staff_status != target.staff_status:
        if body.staff_status == "suspended":
            await _guard_last_superadmin(session, target)
            await _revoke_sessions(session, target.id)
        target.staff_status = body.staff_status
    target.updated_at = utcnow()
    await session.flush()
    return target


async def remove_staff(session: AsyncSession, actor: User, target: User) -> None:
    """Back to a customer: roles removed, status `none`. The user row stays (D25)."""
    _not_self(actor, target)
    await _guard_last_superadmin(session, target)
    await session.exec(delete(UserRole).where(col(UserRole.user_id) == target.id))
    await _revoke_sessions(session, target.id)
    target.staff_status = "none"
    target.updated_at = utcnow()
    await session.flush()
