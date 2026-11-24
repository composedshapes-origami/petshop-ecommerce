"""Server wishlist for logged-in customers (P16, R7)."""

import uuid
from typing import Any

from fastapi import APIRouter, Response, status

from app.core.auth import CurrentUser
from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.schemas.wishlist import WishlistMerge, WishlistRead
from app.services import wishlist as wishlist_service

router = APIRouter(prefix="/wishlist", tags=["wishlist"])

_errors: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}


@router.get("", response_model=WishlistRead, summary="My saved products", responses=_errors)
async def list_wishlist(user: CurrentUser, session: SessionDep, response: Response) -> WishlistRead:
    response.headers["Cache-Control"] = "no-store"
    return WishlistRead(product_ids=await wishlist_service.list_ids(session, user.id))


@router.put(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Save a product",
    responses=_errors,
)
async def add_item(product_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Response:
    await wishlist_service.add(session, user.id, product_id)
    return Response(status_code=204)


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a saved product",
    responses=_errors,
)
async def remove_item(product_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Response:
    await wishlist_service.remove(session, user.id, product_id)
    return Response(status_code=204)


@router.post(
    "/merge",
    response_model=WishlistRead,
    summary="Add a guest wishlist to the account after login (R7)",
    responses=_errors,
)
async def merge(body: WishlistMerge, user: CurrentUser, session: SessionDep) -> WishlistRead:
    return WishlistRead(
        product_ids=await wishlist_service.merge(session, user.id, body.product_ids)
    )
