"""Passwordless login endpoints (R20, D21). No register, password or reset routes."""

from typing import Annotated, Any

from fastapi import APIRouter, Cookie, Depends, Request, Response, status

from app.core.auth import CurrentUser
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError, ErrorResponse
from app.integrations.email import EmailSender, get_email_sender
from app.models.auth import SUPERADMIN_ROLE, User
from app.schemas.auth import LoginCodeRequest, LoginCodeSent, LoginVerifyRequest, MeRead, TokenRead
from app.services import auth as auth_service
from app.services import roles as role_service

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "petshop_refresh"
_COOKIE_PATH = "/api/v1/auth"
_errors: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse},
    401: {"model": ErrorResponse},
}


async def _me(session: SessionDep, user: User) -> MeRead:
    roles = await auth_service.role_names(session, user.id)
    superadmin = SUPERADMIN_ROLE in roles
    is_staff = superadmin or (user.staff_status == "active" and bool(roles))
    permissions, nodes = (
        await role_service.permissions_for_user(session, user.id, superadmin)
        if is_staff
        else ({}, [])
    )
    return MeRead(
        id=user.id,
        email=user.email,
        name=user.name,
        phone=user.phone,
        roles=roles,
        is_superadmin=superadmin,
        staff_status=user.staff_status,
        permissions=permissions,
        admin_node_ids=nodes,
    )


def _set_refresh_cookie(response: Response, raw: str) -> None:
    s = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        raw,
        max_age=s.refresh_token_days * 86400,
        path=_COOKIE_PATH,
        httponly=True,
        secure=s.is_production,
        samesite="lax",
    )


async def _token_response(
    session: SessionDep, response: Response, issued: auth_service.IssuedTokens
) -> TokenRead:
    _set_refresh_cookie(response, issued.refresh_token)
    return TokenRead(
        access_token=issued.access_token,
        expires_in=get_settings().access_token_minutes * 60,
        user=await _me(session, issued.user),
    )


@router.post(
    "/code",
    response_model=LoginCodeSent,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a 6-digit login code (same answer whether or not the account exists)",
    responses={429: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def request_code(
    body: LoginCodeRequest,
    request: Request,
    session: SessionDep,
    sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> LoginCodeSent:
    ip = request.client.host if request.client else None
    await auth_service.request_login_code(session, sender, str(body.email), ip)
    s = get_settings()
    return LoginCodeSent(
        resend_after=s.login_code_resend_seconds, expires_in=s.login_code_minutes * 60
    )


@router.post(
    "/verify",
    response_model=TokenRead,
    summary="Check the code and log in; a new email becomes a customer account",
    responses={**_errors, 403: {"model": ErrorResponse}},
)
async def verify(body: LoginVerifyRequest, response: Response, session: SessionDep) -> TokenRead:
    issued = await auth_service.verify_login_code(session, str(body.email), body.code)
    return await _token_response(session, response, issued)


@router.post(
    "/refresh",
    response_model=TokenRead,
    summary="Rotate the refresh cookie and get a new access token",
    responses=_errors,
)
async def refresh(
    response: Response,
    session: SessionDep,
    petshop_refresh: Annotated[str | None, Cookie()] = None,
) -> TokenRead:
    if not petshop_refresh:
        raise AppError("UNAUTHORIZED", "Silakan masuk.", 401)
    issued = await auth_service.rotate_refresh_token(session, petshop_refresh)
    return await _token_response(session, response, issued)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Log out this device (revokes its refresh token family)",
)
async def logout(
    response: Response,
    session: SessionDep,
    petshop_refresh: Annotated[str | None, Cookie()] = None,
) -> None:
    await auth_service.logout(session, petshop_refresh)
    response.delete_cookie(REFRESH_COOKIE, path=_COOKIE_PATH)


@router.get("/me", response_model=MeRead, summary="The logged-in user", responses=_errors)
async def me(user: CurrentUser, session: SessionDep) -> MeRead:
    return await _me(session, user)
