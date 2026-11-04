"""Admin: activity log (A16, D27). SUPERADMIN only, read-only."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_superadmin
from app.models.auth import User
from app.schemas.common import Page, PageParams
from app.schemas.rbac import ActivityRead
from app.services import activity as activity_service

router = admin_router("/activity", "admin-activity")

CanList = Annotated[User, Depends(require_superadmin("activity", "list"))]
CanView = Annotated[User, Depends(require_superadmin("activity", "view"))]


class ActivityFilters(PageParams):
    user_id: uuid.UUID | None = None
    action: str | None = None
    menu_key: str | None = None
    entity: str | None = None
    entity_id: str | None = None
    granted: bool | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


@router.get(
    "", response_model=Page[ActivityRead], status_code=200, summary="Search the log", name="list"
)
async def list_activity(
    session: SessionDep, _: CanList, q: Annotated[ActivityFilters, Query()]
) -> Page[ActivityRead]:
    rows, total = await activity_service.list_activity(
        session,
        q,
        user_id=q.user_id,
        action=q.action,
        menu_key=q.menu_key,
        entity=q.entity,
        entity_id=q.entity_id,
        granted=q.granted,
        date_from=q.date_from,
        date_to=q.date_to,
    )
    return Page(
        items=[ActivityRead.model_validate(r) for r in rows],
        total=total,
        page=q.page,
        page_size=q.page_size,
    )


@router.get("/{activity_id}", response_model=ActivityRead, status_code=200, summary="One entry")
async def get(
    session: SessionDep, _: CanView, audit: AuditDep, activity_id: uuid.UUID
) -> ActivityRead:
    audit.record("activity", activity_id)
    return ActivityRead.model_validate(await activity_service.get_activity(session, activity_id))
