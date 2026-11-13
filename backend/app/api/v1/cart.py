"""Cart (P6, R8, R12, D7). Preview is public; the rest is the logged-in customer's own cart."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.core.auth import CurrentUser
from app.core.db import SessionDep, SessionFactoryDep
from app.core.errors import ErrorResponse
from app.integrations.midtrans import PaymentGateway, get_payment_gateway
from app.integrations.storage import ObjectStorage, get_storage
from app.schemas.cart import CartItemIn, CartItemsIn, CartRead, MergeRead, QuantityIn
from app.services import cart as cart_service
from app.services.payment_status import sweep_soon

router = APIRouter(prefix="/cart", tags=["cart"])

StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
GatewayDep = Annotated[PaymentGateway, Depends(get_payment_gateway)]
_errors: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}


@router.post(
    "/preview",
    response_model=CartRead,
    status_code=status.HTTP_200_OK,
    summary="Fresh names, prices and stock for a guest cart (nothing is stored)",
)
async def preview(
    body: CartItemsIn,
    session: SessionDep,
    storage: StorageDep,
    tasks: BackgroundTasks,
    factory: SessionFactoryDep,
    gateway: GatewayDep,
) -> CartRead:
    tasks.add_task(sweep_soon, factory, gateway)
    return await cart_service.preview(session, storage, body.items)


@router.get("", response_model=CartRead, summary="My cart", responses=_errors)
async def get(
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    tasks: BackgroundTasks,
    factory: SessionFactoryDep,
    gateway: GatewayDep,
) -> CartRead:
    tasks.add_task(sweep_soon, factory, gateway)
    return await cart_service.read(session, storage, user.id)


@router.post(
    "/items",
    response_model=CartRead,
    status_code=status.HTTP_200_OK,
    summary="Add to my cart (adds to an existing line, capped at stock)",
    responses=_errors,
)
async def add(
    body: CartItemIn, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> CartRead:
    return await cart_service.add(session, storage, user.id, body.variant_id, body.quantity)


@router.put(
    "/items/{variant_id}",
    response_model=CartRead,
    summary="Set a line's quantity (0 removes it)",
    responses=_errors,
)
async def set_quantity(
    variant_id: uuid.UUID,
    body: QuantityIn,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
) -> CartRead:
    return await cart_service.set_quantity(session, storage, user.id, variant_id, body.quantity)


@router.delete(
    "/items/{variant_id}", response_model=CartRead, summary="Remove a line", responses=_errors
)
async def remove(
    variant_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> CartRead:
    return await cart_service.remove(session, storage, user.id, variant_id)


@router.post(
    "/merge",
    response_model=MergeRead,
    status_code=status.HTTP_200_OK,
    summary="Merge the guest cart after login (D7): quantities add up, capped at stock",
    responses=_errors,
)
async def merge(
    body: CartItemsIn, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> MergeRead:
    return await cart_service.merge(session, storage, user.id, body.items)
