"""Admin routers. Every one is built with `admin_router()` so the activity log
and unit of work (D27) wrap all of its routes."""

from typing import Any

from fastapi import APIRouter, Depends

from app.core.audit import get_audit
from app.core.errors import ErrorResponse

ADMIN_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


def admin_router(prefix: str, tag: str) -> APIRouter:
    return APIRouter(
        prefix=f"/admin{prefix}",
        tags=[tag],
        dependencies=[Depends(get_audit, scope="function")],
        responses=ADMIN_ERRORS,
    )
