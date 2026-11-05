"""Request authentication: `CurrentUser` for routes that need a logged-in user."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.db import SessionDep
from app.core.errors import AppError
from app.core.security import access_token_scope, decode_access_token
from app.models.auth import User

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    user_id = decode_access_token(credentials.credentials) if credentials else None
    user = await session.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise AppError("UNAUTHORIZED", "Silakan masuk.", 401)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_token_scope(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    """`admin` only for a session started at /admin/masuk (D25)."""
    return (access_token_scope(credentials.credentials) if credentials else None) or "shop"


TokenScope = Annotated[str, Depends(get_token_scope)]
