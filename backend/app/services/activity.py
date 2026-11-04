"""Reading the admin activity log (A16, D27). There is no write API."""

import uuid
from datetime import datetime

from sqlalchemy import func
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.models.activity import AdminActivity
from app.schemas.common import PageParams


def _filtered(
    *,
    user_id: uuid.UUID | None,
    action: str | None,
    menu_key: str | None,
    entity: str | None,
    entity_id: str | None,
    granted: bool | None,
    date_from: datetime | None,
    date_to: datetime | None,
):
    stmt = select(AdminActivity)
    if user_id:
        stmt = stmt.where(AdminActivity.user_id == user_id)
    if action:
        stmt = stmt.where(AdminActivity.action == action)
    if menu_key:
        stmt = stmt.where(AdminActivity.menu_key == menu_key)
    if entity:
        stmt = stmt.where(AdminActivity.entity == entity)
    if entity_id:
        stmt = stmt.where(AdminActivity.entity_id == entity_id)
    if granted is not None:
        stmt = stmt.where(AdminActivity.granted == granted)
    if date_from:
        stmt = stmt.where(col(AdminActivity.created_at) >= date_from)
    if date_to:
        stmt = stmt.where(col(AdminActivity.created_at) < date_to)
    return stmt


async def list_activity(
    session: AsyncSession, page: PageParams, *, limit: int | None = None, **filters: object
) -> tuple[list[AdminActivity], int]:
    stmt = _filtered(**filters)  # type: ignore[arg-type]
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    ordered = stmt.order_by(col(AdminActivity.created_at).desc())
    ordered = ordered.limit(limit) if limit else ordered.offset(page.offset).limit(page.page_size)
    rows = (await session.exec(ordered)).all()
    return list(rows), total


async def get_activity(session: AsyncSession, activity_id: uuid.UUID) -> AdminActivity:
    row = (await session.exec(select(AdminActivity).where(AdminActivity.id == activity_id))).first()
    if row is None:
        raise AppError("NOT_FOUND", "Catatan tidak ditemukan.", 404)
    return row
