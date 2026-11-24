"""Auth for the job endpoints an outside scheduler calls (D36, R25).

The Render free plan has no worker (D34), so a free scheduler (cron-job.org,
GitHub Actions) POSTs these with `Authorization: Bearer <JOBS_SECRET>`.
"""

import hmac
from typing import Annotated

from fastapi import Header

from app.core.config import get_settings
from app.core.errors import AppError


def verify_jobs(authorization: Annotated[str | None, Header()] = None) -> None:
    secret = get_settings().jobs_secret
    if not secret:
        raise AppError("JOBS_NOT_CONFIGURED", "JOBS_SECRET is not set.", 503)
    expected = f"Bearer {secret}".encode()
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected):
        raise AppError("UNAUTHORIZED", "Invalid job credentials.", 401)
