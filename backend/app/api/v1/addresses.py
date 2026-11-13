"""The logged-in customer's saved addresses (R13)."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from app.core.auth import CurrentUser
from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.integrations.shipping import ShippingProvider, get_shipping_provider
from app.schemas.cart import AddressIn, CustomerAddressRead
from app.services import addresses as address_service

router = APIRouter(prefix="/addresses", tags=["addresses"])

ProviderDep = Annotated[ShippingProvider, Depends(get_shipping_provider)]
_errors: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


@router.get(
    "",
    response_model=list[CustomerAddressRead],
    summary="My addresses",
    responses=_errors,
    name="list",
)
async def list_mine(user: CurrentUser, session: SessionDep) -> list[CustomerAddressRead]:
    rows = await address_service.list_addresses(session, user.id)
    return [CustomerAddressRead.model_validate(a) for a in rows]


@router.post(
    "",
    response_model=CustomerAddressRead,
    status_code=status.HTTP_201_CREATED,
    summary="Save an address",
    responses=_errors,
)
async def create(
    body: AddressIn, user: CurrentUser, session: SessionDep, provider: ProviderDep
) -> CustomerAddressRead:
    a = await address_service.create(session, provider, user.id, body)
    await session.commit()
    return CustomerAddressRead.model_validate(a)


@router.put(
    "/{address_id}",
    response_model=CustomerAddressRead,
    summary="Edit an address",
    responses=_errors,
)
async def update(
    address_id: uuid.UUID,
    body: AddressIn,
    user: CurrentUser,
    session: SessionDep,
    provider: ProviderDep,
) -> CustomerAddressRead:
    a = await address_service.get_address(session, user.id, address_id)
    a = await address_service.update_address(session, provider, a, body)
    await session.commit()
    return CustomerAddressRead.model_validate(a)


@router.delete(
    "/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete an address",
    responses=_errors,
)
async def delete(address_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Response:
    a = await address_service.get_address(session, user.id, address_id)
    await address_service.delete_address(session, a)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
