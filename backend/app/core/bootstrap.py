"""The first user: SUPERADMIN_EMAIL from .env (R21, D22).

Runs on every backend start. Idempotent and safe with several workers starting at
once (every write is INSERT ... ON CONFLICT DO NOTHING). It only ever grants:
changing SUPERADMIN_EMAIL adds a superadmin, it never removes the old one.
"""

import logging

from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings
from app.core.ids import new_id
from app.core.security import normalize_email
from app.models.auth import SUPERADMIN_ROLE, Role, User, UserRole

log = logging.getLogger("bootstrap")


async def ensure_superadmin(session: AsyncSession, settings: Settings) -> User | None:
    if settings.superadmin_email is None:
        # Production never gets here: Settings refuses to load without it.
        log.warning("SUPERADMIN_EMAIL is not set; no superadmin was created")
        return None
    email = normalize_email(str(settings.superadmin_email))

    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        insert(Role)
        .values(id=new_id(), name=SUPERADMIN_ROLE, is_system=True)
        .on_conflict_do_nothing(index_elements=["name"])
    )
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        insert(User)
        .values(id=new_id(), email=email, is_active=True)
        .on_conflict_do_nothing(index_elements=["email"])
    )
    role = (await session.exec(select(Role).where(Role.name == SUPERADMIN_ROLE))).one()
    user = (await session.exec(select(User).where(User.email == email))).one()
    if user.staff_status != "active":
        user.staff_status = "active"  # the SUPERADMIN is always active staff (D25)
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        insert(UserRole)
        .values(user_id=user.id, role_id=role.id)
        .on_conflict_do_nothing(index_elements=["user_id", "role_id"])
    )
    await session.commit()

    others = (
        await session.exec(
            select(User.email)
            .join(UserRole, col(UserRole.user_id) == col(User.id))
            .where(UserRole.role_id == role.id, User.email != email)
            .order_by(User.email)
        )
    ).all()
    if others:
        log.warning(
            "other superadmins exist besides SUPERADMIN_EMAIL; remove them in "
            "Roles & Permissions if they shouldn't have full access: %s",
            ", ".join(others),
        )
    log.info("superadmin ready: %s", email)
    return user
