"""Scheduled jobs for an outside scheduler (D34, D36). Bearer JOBS_SECRET, no Origin.

The worker runs the same jobs in compose; on Render's free plan a free
scheduler calls these instead.
"""

from fastapi import APIRouter, Depends, status

from app.core.db import SessionDep
from app.core.errors import ErrorResponse
from app.core.jobs import verify_jobs
from app.integrations.marketplaces import get_marketplace_channel
from app.schemas.marketplace import SyncResult
from app.schemas.retention import RetentionRunResult
from app.services import marketplace, retention

router = APIRouter(tags=["jobs"])

RETENTION_JOB = "/jobs/data-retention"
MARKETPLACE_SYNC_JOB = "/jobs/marketplace-sync"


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


@router.post(
    MARKETPLACE_SYNC_JOB,
    response_model=SyncResult,
    status_code=status.HTTP_200_OK,
    summary="Import platform orders and push our stock balance (R24; every 15 minutes)",
    dependencies=[Depends(verify_jobs)],
    responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def marketplace_sync(session: SessionDep) -> SyncResult:
    return SyncResult(
        platforms=await marketplace.sync_all(session, get_marketplace_channel, commit=True)
    )
