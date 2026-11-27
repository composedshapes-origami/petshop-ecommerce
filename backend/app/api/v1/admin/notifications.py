"""Admin: A23 push notifications, every staff member for themselves (R27, D46).

Not an RBAC section: any active staff member may open it (`require_admin`), but
only events for sections they can List are offered, and the same check runs again
when each notification is sent (D26). Saving a device goes through
`POST /api/v1/push/subscriptions` with `audience: staff`.
"""

from fastapi import status

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import AdminUser
from app.schemas.push import PushStaffEvent, PushTestIn, PushTestResult
from app.services import push, push_devices

router = admin_router("/notifikasi", "admin-notifications")

SECTION = "notifikasi"


@router.get(
    "/events",
    response_model=list[PushStaffEvent],
    status_code=status.HTTP_200_OK,
    summary="Staff events this person may receive (sections they can List)",
    name="events",
)
async def events(session: SessionDep, user: AdminUser, audit: AuditDep) -> list[PushStaffEvent]:
    audit.menu_key, audit.action = SECTION, "list"
    return await push_devices.staff_events(session, user)


@router.post(
    "/test",
    response_model=PushTestResult,
    status_code=status.HTTP_200_OK,
    summary="Send a test notification to this device (or all my devices)",
    name="test",
)
async def send_test(
    session: SessionDep, user: AdminUser, audit: AuditDep, body: PushTestIn
) -> PushTestResult:
    audit.menu_key, audit.action = SECTION, "create"
    devices = [
        d
        for d in await push_devices.list_devices(session, user.id)
        if not d.disabled
        and (body.endpoint is None or d.device_key == push_devices.device_key(body.endpoint))
    ]
    queued = False
    if devices:
        queued = push.queue_test(session, user.id, body.endpoint, staff=True) is not None
    audit.record("push_test", None, devices=len(devices))
    return PushTestResult(queued=queued, devices=len(devices))
