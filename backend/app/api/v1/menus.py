"""Public storefront menus (A13, R22). The admin menu is never public."""

from typing import Literal

from fastapi import APIRouter, Response, status

from app.core.db import SessionDep
from app.schemas.rbac import MenuRead
from app.services import menus as menu_service

router = APIRouter(tags=["menus"])


@router.get(
    "/menus/{menu_key}",
    response_model=MenuRead,
    status_code=status.HTTP_200_OK,
    summary="Header or footer menu for the storefront",
)
async def get(
    session: SessionDep, response: Response, menu_key: Literal["header", "footer"]
) -> MenuRead:
    response.headers["Cache-Control"] = "public, max-age=0, s-maxage=60, stale-while-revalidate=300"
    nodes = await menu_service.get_tree(session, menu_key)
    for n in nodes:
        n.permission_key = None
    return MenuRead(menu_key=menu_key, nodes=nodes)
