"""Admin permission checks (D20, D26).

`require_permission("<menu key>", "<action>")` is the one dependency every
admin route uses. The role/permission tables (D26) arrive in M5. Until then
only the `superadmin` role passes, which is already true under D26 (superadmin
holds every permission), so routes written now won't change when the real
check lands.
"""

from collections.abc import Awaitable, Callable
from typing import Literal

from app.core.auth import CurrentUser
from app.core.db import SessionDep
from app.core.errors import AppError
from app.models.auth import SUPERADMIN_ROLE, User
from app.services.auth import role_names

Action = Literal["list", "view", "create", "update", "delete", "export"]


def require_permission(menu_key: str, action: Action) -> Callable[..., Awaitable[User]]:
    async def dependency(session: SessionDep, user: CurrentUser) -> User:
        roles = await role_names(session, user.id)
        if SUPERADMIN_ROLE not in roles:
            raise AppError(
                "FORBIDDEN",
                "Anda tidak punya izin untuk tindakan ini.",
                403,
                {"menu": menu_key, "action": action},
            )
        return user

    dependency.__name__ = f"require_{menu_key}_{action}"
    return dependency
