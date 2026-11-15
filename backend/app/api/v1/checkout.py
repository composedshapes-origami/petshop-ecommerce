"""Checkout and the customer's own orders (P7, P8, R13-R16).

Login required (R12). Prices, shipping costs and discounts are always worked
out here; the browser only sends choices.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.core.auth import CurrentUser
from app.core.db import SessionDep, SessionFactoryDep
from app.core.errors import ErrorResponse
from app.integrations.midtrans import PaymentGateway, get_payment_gateway
from app.integrations.shipping import ShippingProvider, get_shipping_provider
from app.integrations.storage import ObjectStorage, get_storage
from app.schemas.cart import (
    CheckoutIn,
    CheckoutRead,
    CustomerOrderListItem,
    CustomerOrderRead,
    OrderGroup,
    PaymentSession,
    QuoteIn,
    QuoteRead,
    ShippingOptionsRead,
)
from app.schemas.common import Page, PageParams
from app.services import cart as cart_service
from app.services import checkout as checkout_service
from app.services import payment_status
from app.services import shipping as shipping_service

router = APIRouter(tags=["checkout"])

StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
ProviderDep = Annotated[ShippingProvider, Depends(get_shipping_provider)]
GatewayDep = Annotated[PaymentGateway, Depends(get_payment_gateway)]
_errors: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


@router.get(
    "/checkout/shipping-options",
    response_model=ShippingOptionsRead,
    summary="Shipping tiers for my cart to a district (R16)",
    responses=_errors,
)
async def shipping_options(
    district_id: Annotated[str, Query(pattern=r"^\d{1,20}$")],
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    provider: ProviderDep,
) -> ShippingOptionsRead:
    cart = await cart_service.read(session, storage, user.id)
    return await shipping_service.options(session, provider, district_id, cart.weight_grams)


@router.post(
    "/checkout/quote",
    response_model=QuoteRead,
    status_code=status.HTTP_200_OK,
    summary="Subtotal, discount, shipping and total for the current choices",
    responses=_errors,
)
async def quote(
    body: QuoteIn,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    provider: ProviderDep,
) -> QuoteRead:
    return await checkout_service.quote(session, storage, provider, user, body)


@router.post(
    "/checkout",
    response_model=CheckoutRead,
    status_code=status.HTTP_201_CREATED,
    summary="Place the order (reserves stock) and open payment",
    responses=_errors,
)
async def place_order(
    body: CheckoutIn,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    provider: ProviderDep,
    gateway: GatewayDep,
) -> CheckoutRead:
    return await checkout_service.place_order(session, storage, provider, gateway, user, body)


@router.get(
    "/orders",
    response_model=Page[CustomerOrderListItem],
    summary="My order history, newest first (P10)",
    responses=_errors,
)
async def list_orders(
    user: CurrentUser,
    session: SessionDep,
    gateway: GatewayDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
    group: OrderGroup = "all",
) -> Page[CustomerOrderListItem]:
    # Unpaid orders past their window are settled first, so none shows as payable (D9).
    await checkout_service.settle_my_overdue(session, gateway, user.id)
    params = PageParams(page=page, page_size=page_size)
    items, total = await checkout_service.list_own_orders(session, user.id, params, group)
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/orders/{order_id}",
    response_model=CustomerOrderRead,
    summary="One of my orders, with its status from the server",
    responses=_errors,
)
async def get_order(
    order_id: uuid.UUID,
    user: CurrentUser,
    session: SessionDep,
    gateway: GatewayDep,
    tasks: BackgroundTasks,
    factory: SessionFactoryDep,
) -> CustomerOrderRead:
    order = await checkout_service.get_own_order(session, user.id, order_id)
    # Its window may have passed with no worker around (Render): settle it now (D9).
    if await payment_status.settle_overdue(session, gateway, order.id) != "skipped":
        order = await checkout_service.get_own_order(session, user.id, order_id)
        await session.refresh(order)
    tasks.add_task(payment_status.sweep_soon, factory, gateway)
    return await checkout_service.customer_order(session, order)


@router.post(
    "/orders/{order_id}/payment",
    response_model=PaymentSession,
    status_code=status.HTTP_200_OK,
    summary="The Snap token to pay a pending order (created if missing); re-checks Midtrans",
    responses=_errors,
)
async def payment(
    order_id: uuid.UUID, user: CurrentUser, session: SessionDep, gateway: GatewayDep
) -> PaymentSession:
    order = await checkout_service.get_own_order(session, user.id, order_id)
    # A lost notification mustn't leave a paid order waiting: ask Midtrans (R15, D8).
    if await payment_status.recheck(session, gateway, order.id) not in ("skipped", "none"):
        order = await checkout_service.get_own_order(session, user.id, order_id)
        await session.refresh(order)
    return await checkout_service.ensure_snap(session, gateway, order, user)
