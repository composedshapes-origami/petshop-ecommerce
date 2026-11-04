"""Admin activity logging + the admin unit of work (D27).

`AuditDep` wraps every admin request (function-scoped yield dependency, so
it runs before the response is sent and sees errors from the permission
checks). It is also the **transaction boundary** for admin requests:

- success: services have only *flushed*; the log row is added and both are
  committed together, so no change exists without its log row;
- failure (401/403/404/409/422/…): everything is rolled back, then a row
  recording the refused or failed attempt is committed.

Routers describe what happened with `audit.record(...)`. Never log codes,
tokens or cookies; snapshots hold only the fields that changed.
"""

import logging
import uuid
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel

from app.core.db import SessionDep
from app.core.errors import AppError
from app.models.activity import AdminActivity
from app.models.auth import User

log = logging.getLogger(__name__)

_METHOD_ACTION = {
    "GET": "list",
    "POST": "create",
    "PUT": "update",
    "PATCH": "update",
    "DELETE": "delete",
}


@dataclass
class Audit:
    method: str
    path: str
    ip: str | None
    user_agent: str | None
    request_id: str | None
    user_id: uuid.UUID | None = None
    user_email: str | None = None
    role_names: list[str] = field(default_factory=lambda: [])
    menu_key: str | None = None
    action: str | None = None
    granted: bool = True
    entity: str | None = None
    entity_id: str | None = None
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
    details: dict[str, Any] | None = None
    skip: bool = False

    def set_user(self, user: User, role_names: list[str]) -> None:
        # Plain copies: a rollback expires ORM objects, and reading them then needs I/O.
        self.user_id, self.user_email, self.role_names = user.id, user.email, list(role_names)

    def record(
        self,
        entity: str,
        entity_id: uuid.UUID | str | None = None,
        *,
        before: dict[str, Any] | BaseModel | None = None,
        after: dict[str, Any] | BaseModel | None = None,
        **details: Any,
    ) -> None:
        """Describe the change. `before`/`after` are reduced to the fields that differ."""
        self.entity = entity
        self.entity_id = str(entity_id) if entity_id is not None else None
        b, a = _plain(before), _plain(after)
        if b is not None and a is not None:
            changed = {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
            b = {k: v for k, v in b.items() if k in changed}
            a = {k: v for k, v in a.items() if k in changed}
        self.before, self.after = b, a
        if details:
            self.details = {**(self.details or {}), **_plain(details)}  # type: ignore[dict-item]

    def to_row(self, status_code: int) -> AdminActivity:
        return AdminActivity(
            user_id=self.user_id,
            user_email=self.user_email,
            role_names=self.role_names,
            ip=self.ip,
            user_agent=self.user_agent,
            request_id=self.request_id,
            menu_key=self.menu_key,
            action=self.action or _METHOD_ACTION.get(self.method, self.method.lower()),
            granted=self.granted,
            entity=self.entity,
            entity_id=self.entity_id,
            method=self.method,
            path=self.path,
            status_code=status_code,
            before=self.before,
            after=self.after,
            details=self.details,
        )


def _plain(value: Any) -> Any:
    """JSON-safe copy (UUIDs, datetimes → str) of a dict or model."""
    if value is None:
        return None
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    from pydantic import TypeAdapter

    return TypeAdapter(Any).dump_python(value, mode="json")


def _status_of(exc: BaseException) -> int:
    if isinstance(exc, AppError):
        return exc.status_code
    if isinstance(exc, HTTPException):
        return exc.status_code
    if isinstance(exc, RequestValidationError):
        return 422
    return 500


async def get_audit(request: Request, session: SessionDep):
    audit = Audit(
        method=request.method,
        path=request.url.path,
        ip=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:300] or None,
        request_id=request.headers.get("x-request-id"),
    )
    try:
        yield audit
    except BaseException as exc:
        await session.rollback()
        status = _status_of(exc)
        if status in (401, 403):
            audit.granted = False
        if status >= 500:
            audit.details = {**(audit.details or {}), "error": type(exc).__name__}
        try:
            session.add(audit.to_row(status))
            await session.commit()
        except Exception:
            log.exception("could not write the admin activity log row")
            await session.rollback()
        raise
    else:
        if not audit.skip:
            session.add(audit.to_row(200))
        await session.commit()


AuditDep = Annotated[Audit, Depends(get_audit, scope="function")]
