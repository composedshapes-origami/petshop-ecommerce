"""Admin: Menu Builder (A13, D19) and the staff sidebar.

Header and footer need `menus`. The `admin` menu decides which sections
exist for RBAC, so only a SUPERADMIN may edit it (D26).
"""

from typing import Annotated

from fastapi import Depends, status

from app.api.v1.admin import admin_router
from app.core.admin_sections import SELF_SECTIONS, section_for_url
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.errors import AppError
from app.core.permissions import AdminUser, is_superadmin, require_permission
from app.models.auth import User
from app.models.rbac import MenuKey
from app.schemas.rbac import MenuNodeOut, MenuRead, MenuUpdate
from app.services import menus as menu_service
from app.services import roles as role_service

router = admin_router("/menus", "admin-menus")

CanView = Annotated[User, Depends(require_permission("menus", "view"))]
CanUpdate = Annotated[User, Depends(require_permission("menus", "update"))]


@router.get(
    "/sidebar",
    response_model=MenuRead,
    status_code=status.HTTP_200_OK,
    summary="The admin menu, filtered to what the current staff member can List",
    name="sidebar",
)
async def sidebar(session: SessionDep, user: AdminUser, audit: AuditDep) -> MenuRead:
    audit.skip = True  # rendered on every admin page; not an activity worth a row
    superadmin = await is_superadmin(session, user)
    _, listed = await role_service.permissions_for_user(session, user.id, superadmin)
    allowed = set(listed)
    tree = await menu_service.get_tree(session, "admin")

    def keep(nodes: list[MenuNodeOut]) -> list[MenuNodeOut]:
        out: list[MenuNodeOut] = []
        for n in nodes:
            if n.children is not None:
                kids = keep(n.children)
                if kids:
                    out.append(n.model_copy(update={"children": kids}))
            elif n.id in allowed or section_for_url(n.url) in SELF_SECTIONS:
                out.append(n)
        return out

    return MenuRead(menu_key="admin", nodes=keep(tree))


@router.get(
    "/{menu_key}",
    response_model=MenuRead,
    status_code=status.HTTP_200_OK,
    summary="A menu tree for the Menu Builder",
)
async def get(session: SessionDep, _: CanView, menu_key: MenuKey) -> MenuRead:
    return MenuRead(menu_key=menu_key, nodes=await menu_service.get_tree(session, menu_key))


@router.put(
    "/{menu_key}",
    response_model=MenuRead,
    status_code=status.HTTP_200_OK,
    summary="Replace a menu tree (usednd-menu onChange)",
)
async def update(
    session: SessionDep, user: CanUpdate, audit: AuditDep, menu_key: MenuKey, body: MenuUpdate
) -> MenuRead:
    if menu_key == "admin" and not await is_superadmin(session, user):
        raise AppError("SUPERADMIN_ONLY", "Hanya SUPERADMIN yang bisa mengubah menu admin.", 403)
    before = await menu_service.get_tree(session, menu_key)
    counts = await menu_service.replace_tree(session, menu_key, body.nodes)
    after = await menu_service.get_tree(session, menu_key)
    audit.record(
        "menu",
        menu_key,
        before={"nodes": [n.model_dump(mode="json") for n in before]},
        after={"nodes": [n.model_dump(mode="json") for n in after]},
        **counts,
    )
    return MenuRead(menu_key=menu_key, nodes=after)
