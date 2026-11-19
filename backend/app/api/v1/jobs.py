"""Scheduled jobs for an outside scheduler (D34, D36). Bearer JOBS_SECRET, no Origin.

The worker runs the same jobs in compose; on Render's free plan a free
scheduler calls these instead.
"""

from fastapi import APIRouter, Depends, status

from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.core.jobs import verify_jobs
from app.schemas.retention import RetentionRunResult
from app.services import retention

router = APIRouter(tags=["jobs"])

RETENTION_JOB = "/jobs/data-retention"


@router.post(
    RETENTION_JOB,
    response_model=RetentionRunResult,
    status_code=status.HTTP_200_OK,
    summary="Remove business data older than the retention period (R25; run monthly)",
    dependencies=[Depends(verify_jobs)],
    responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def data_retention(session: SessionDep) -> RetentionRunResult:
    return RetentionRunResult.model_validate(await retention.purge(session))
