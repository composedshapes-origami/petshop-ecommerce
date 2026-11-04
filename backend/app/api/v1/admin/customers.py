"""Admin: customer database (A6). Permission key `customers`."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.common import Page, PageParams
from app.schemas.orders import CustomerListItem, CustomerRead, CustomerSort
from app.services import customers as customer_service

router = admin_router("/customers", "admin-customers")

CanList = Annotated[User, Depends(require_permission("customers", "list"))]
CanView = Annotated[User, Depends(require_permission("customers", "view"))]


class CustomerFilters(PageParams):
    q: str | None = None
    sort: CustomerSort = "newest"
    date_from: datetime | None = None
    """Joined from (UTC)."""
    date_to: datetime | None = None


@router.get(
    "",
    response_model=Page[CustomerListItem],
    status_code=200,
    summary="Search customers",
    name="list",
)
async def list_customers(
    session: SessionDep, _: CanList, q: Annotated[CustomerFilters, Query()]
) -> Page[CustomerListItem]:
    items, total = await customer_service.list_customers(
        session, q, q=q.q, sort=q.sort, date_from=q.date_from, date_to=q.date_to
    )
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.get(
    "/{user_id}",
    response_model=CustomerRead,
    status_code=200,
    summary="One customer: orders, spend, addresses",
)
async def get(session: SessionDep, _: CanView, audit: AuditDep, user_id: uuid.UUID) -> CustomerRead:
    audit.record("customer", user_id)
    return await customer_service.get_customer(session, user_id)
