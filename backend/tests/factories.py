"""Test helpers: seed RBAC from the migration, make users and tokens."""

import importlib.util
import uuid
from pathlib import Path
from types import ModuleType
from typing import Any

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.bootstrap import ensure_superadmin
from app.core.config import Settings
from app.core.security import create_access_token
from app.models.auth import Role, User, UserRole
from app.models.rbac import MenuNode, Permission, RolePermission

OWNER = "owner@toko.id"
_MIGRATION = Path(__file__).parents[1] / "alembic" / "versions" / "20261104_0004_rbac.py"


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("rbac_migration", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_SEED = _migration()


async def seed_rbac(session: AsyncSession) -> None:
    """Same permissions and admin menu as migration 0004 (tables are create_all'd in tests)."""
    if (await session.exec(select(Permission))).first():
        return
    for code, label, position in _SEED.PERMISSIONS:
        session.add(Permission(code=code, label=label, position=position))

    def add(menu_key: str, items: list[Any], parent: uuid.UUID | None = None) -> None:
        for position, (text, url, icon, children) in enumerate(items):
            node = MenuNode(
                id=uuid.uuid7(),
                menu_key=menu_key,
                parent_id=parent,
                position=position,
                text=text,
                url=url,
                icon=icon,
                is_parent=children is not None,
                permission_key=_SEED._section(url) if menu_key == "admin" else None,
            )
            session.add(node)
            if children is not None:
                add(menu_key, children, node.id)

    add("admin", _SEED.ADMIN_MENU)
    add("header", _SEED.HEADER_MENU)
    add("footer", _SEED.FOOTER_MENU)
    await session.commit()


def bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def superadmin(session: AsyncSession) -> User:
    await seed_rbac(session)
    user = await ensure_superadmin(session, Settings(app_env="test", superadmin_email=OWNER))  # pyright: ignore[reportCallIssue]
    assert user is not None
    await session.refresh(user)
    return user


async def customer(session: AsyncSession, email: str = "pelanggan@example.com") -> User:
    user = User(email=email)
    session.add(user)
    await session.commit()
    return user


async def staff(
    session: AsyncSession,
    grants: dict[str, list[str]] | None = None,
    email: str = "gudang@toko.id",
    status: str = "active",
) -> User:
    """A staff member with one role granting `{section: [actions]}` on its admin nodes."""
    await seed_rbac(session)
    role = Role(name=f"role-{uuid.uuid4().hex[:8]}")
    user = User(email=email, name="Staf", staff_status=status)
    session.add_all([role, user])
    await session.flush()
    session.add(UserRole(user_id=user.id, role_id=role.id))
    for section, actions in (grants or {}).items():
        nodes = (
            await session.exec(
                select(MenuNode.id).where(
                    MenuNode.menu_key == "admin",
                    MenuNode.permission_key == section,
                    col(MenuNode.is_parent).is_(False),
                )
            )
        ).all()
        for node_id in nodes:
            for action in {*actions, "list"}:
                session.add(
                    RolePermission(role_id=role.id, menu_node_id=node_id, permission_code=action)
                )
    await session.commit()
    return user


async def admin_node_ids(session: AsyncSession, section: str) -> list[uuid.UUID]:
    return list(
        (
            await session.exec(
                select(MenuNode.id).where(
                    MenuNode.menu_key == "admin", MenuNode.permission_key == section
                )
            )
        ).all()
    )
