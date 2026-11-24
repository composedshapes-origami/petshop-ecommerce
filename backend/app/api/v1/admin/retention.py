"""Admin: data retention (A20, R25). SUPERADMIN only, section `settings` (D25)."""

from typing import Annotated

from fastapi import Depends

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_superadmin
from app.models.auth import User
from app.models.base import utcnow
from app.schemas.retention import RetentionRead, RetentionUpdate
from app.services import retention

router = admin_router("/settings/retention", "admin-retention")

CanView = Annotated[User, Depends(require_superadmin("settings", "view"))]
CanUpdate = Annotated[User, Depends(require_superadmin("settings", "update"))]


async def _read(session: SessionDep) -> RetentionRead:
    row = await retention.get_setting(session)
    longest = await retention.longest_warranty(session)
    editor = await session.get(User, row.updated_by) if row.updated_by else None
    return RetentionRead(
        years=row.years,
        min_years=max(retention.MIN_YEARS, -(-longest.months // 12)),
        longest_warranty_months=longest.months,
        longest_warranty_product=longest.product_name,
        cutoff=retention.cutoff_for(utcnow(), row.years),
        due=await retention.preview(session),
        updated_at=row.updated_at,
        updated_by_email=editor.email if editor else None,
        last_run_at=row.last_run_at,
        last_run_result=row.last_run_result,
    )


@router.get(
    "",
    response_model=RetentionRead,
    status_code=200,
    summary="Retention period, longest warranty and what the next run removes",
    name="get",
)
async def get_retention(session: SessionDep, _: CanView) -> RetentionRead:
    return await _read(session)


@router.put(
    "",
    response_model=RetentionRead,
    status_code=200,
    summary="Change the retention period (refused below the longest warranty)",
    name="update",
)
async def update_retention(
    session: SessionDep, user: CanUpdate, audit: AuditDep, body: RetentionUpdate
) -> RetentionRead:
    before = (await retention.get_setting(session)).years
    row = await retention.set_years(session, body.years, user.id)
    audit.record("data_retention", "1", before={"years": before}, after={"years": row.years})
    return await _read(session)
