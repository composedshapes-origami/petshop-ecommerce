"""The platforms' redirect back after the SUPERADMIN approves our app (R24, D44).

`GET /api/v1/marketplace/callback`, one URL for every platform, registered on each app as
`https://<shop domain>/api/v1/marketplace/callback` (through the shop's /api proxy, D34).
No session cookie reaches it: the single-use `state` (bound to the SUPERADMIN who started
it, 15 minutes) is the proof. The browser always lands back on /admin/marketplace with
`?connected=<platform>` or `?connect_error=<code>`; details stay in the logs.
"""

import logging
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError
from app.integrations.marketplaces import get_marketplace_channel
from app.models.activity import AdminActivity
from app.models.auth import User
from app.services import marketplace as svc

log = logging.getLogger(__name__)

router = APIRouter(tags=["marketplace"])

CALLBACK = "/marketplace/callback"


def _back(**query: str) -> RedirectResponse:
    base = get_settings().app_url.rstrip("/")
    return RedirectResponse(f"{base}/admin/marketplace?{urlencode(query)}", status_code=303)


@router.get(
    CALLBACK,
    status_code=303,
    response_class=RedirectResponse,
    summary="Platform authorisation callback; redirects to /admin/marketplace",
)
async def callback(request: Request, session: SessionDep) -> RedirectResponse:
    params = dict(request.query_params.items())
    try:
        conn, user_id = await svc.finish_connect(session, params, get_marketplace_channel)
    except AppError as exc:
        await session.rollback()
        log.warning("marketplace callback refused: %s %s", exc.code, exc.details)
        return _back(connect_error=exc.code)
    user = await session.get(User, user_id) if user_id else None
    # Same shape as AuditDep's rows (D27): who connected what, never the tokens.
    session.add(
        AdminActivity(
            user_id=user_id,
            user_email=user.email if user else None,
            menu_key="marketplace",
            action="update",
            entity="marketplace_connection",
            entity_id=str(conn.id),
            method="GET",
            path=request.url.path,
            status_code=303,
            after={"status": conn.status, "shop": conn.shop_name},
            details={"platform": conn.platform},
        )
    )
    await session.commit()
    return _back(connected=conn.platform)
