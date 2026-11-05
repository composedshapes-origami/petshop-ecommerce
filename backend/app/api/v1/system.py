from fastapi import APIRouter, Response, status
from sqlalchemy import column, table
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import select

from app.core.config import get_settings
from app.core.db import SessionDep
from app.schemas.system import HealthRead

router = APIRouter(tags=["system"])

API_VERSION = "0.1.0"

_pg_extension = table("pg_extension", column("extname"), column("extversion"))
_TIMESCALE_VERSION = select(_pg_extension.c.extversion).where(
    _pg_extension.c.extname == "timescaledb"
)


@router.get(
    "/health",
    response_model=HealthRead,
    status_code=status.HTTP_200_OK,
    summary="Liveness and database check (N6)",
    responses={503: {"model": HealthRead}},
)
async def health(session: SessionDep, response: Response) -> HealthRead:
    try:
        ts_version = (await session.exec(_TIMESCALE_VERSION)).first()
    except SQLAlchemyError, OSError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthRead(status="degraded", database="down", version=API_VERSION)

    ok = ts_version is not None or not get_settings().timescale_enabled
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthRead(
        status="ok" if ok else "degraded",
        database="up",
        timescaledb=ts_version,
        version=API_VERSION,
    )
