"""Admin: sales reports, best sellers (A8, A9) and dashboard home (A12)."""

import datetime as dt
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel, Field

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.models.auth import User
from app.schemas.reports import (
    BestBy,
    BestLevel,
    BestSellersReport,
    Dashboard,
    Granularity,
    SalesReport,
)
from app.services import reports as report_service

router = admin_router("", "admin-reports")

CanReport = Annotated[User, Depends(require_permission("reports", "list"))]
CanDashboard = Annotated[User, Depends(require_permission("dashboard", "list"))]


class RangeParams(BaseModel):
    date_from: dt.date
    """WIB calendar day, inclusive."""
    date_to: dt.date
    """WIB calendar day, inclusive."""


class SalesParams(RangeParams):
    granularity: Granularity = "day"


class BestParams(RangeParams):
    by: BestBy = "quantity"
    level: BestLevel = "product"
    limit: int = Field(default=20, ge=1, le=200)


@router.get(
    "/reports/sales",
    response_model=SalesReport,
    status_code=200,
    summary="Revenue, orders and AOV by day, week or month",
    name="sales",
)
async def sales(
    session: SessionDep, _: CanReport, audit: AuditDep, q: Annotated[SalesParams, Query()]
) -> SalesReport:
    audit.record("report", "sales", **q.model_dump(mode="json"))
    return await report_service.sales_report(session, q.date_from, q.date_to, q.granularity)


@router.get(
    "/reports/best-sellers",
    response_model=BestSellersReport,
    status_code=200,
    summary="Top products or variants by quantity or revenue",
    name="best_sellers",
)
async def best_sellers(
    session: SessionDep, _: CanReport, audit: AuditDep, q: Annotated[BestParams, Query()]
) -> BestSellersReport:
    audit.record("report", "best_sellers", **q.model_dump(mode="json"))
    return await report_service.best_sellers(
        session, q.date_from, q.date_to, by=q.by, level=q.level, limit=q.limit
    )


@router.get(
    "/dashboard",
    response_model=Dashboard,
    status_code=200,
    summary="Today, this month, work waiting, low stock, 30-day chart",
    name="dashboard",
)
async def dashboard(session: SessionDep, _: CanDashboard, audit: AuditDep) -> Dashboard:
    audit.skip = True  # the admin home page; not an activity worth a row
    return await report_service.dashboard(session)
