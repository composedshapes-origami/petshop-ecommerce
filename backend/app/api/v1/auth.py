"""Passwordless login endpoints (R20, D21). No register, password or reset routes."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response, status
from sqlmodel import select

from app.core.auth import CurrentUser, TokenScope
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError, ErrorResponse
from app.core.security import normalize_email
from app.integrations.email import EmailSender, OutgoingEmail, get_email_sender
from app.models.auth import SUPERADMIN_ROLE, User
from app.schemas.auth import (
    LoginCodeRequest,
    LoginCodeSent,
    LoginVerifyRequest,
    LogoutIn,
    MeRead,
    TokenRead,
)
from app.services import account as account_service
from app.services import auth as auth_service
from app.services import roles as role_service

router = APIRouter(prefix="/auth", tags=["auth"])

log = logging.getLogger(__name__)

REFRESH_COOKIE = "petshop_refresh"
_COOKIE_PATH = "/api/v1/auth"
_errors: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse},
    401: {"model": ErrorResponse},
}


async def build_me(session: SessionDep, user: User, scope: str = "shop") -> MeRead:
    roles = await auth_service.role_names(session, user.id)
    superadmin = SUPERADMIN_ROLE in roles
    admin_session = scope == "admin"
    is_staff = admin_session and (superadmin or (user.staff_status == "active" and bool(roles)))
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
        can_change_email=not account_service.is_main_superadmin(user),
        admin_session=admin_session,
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
        user=await build_me(session, issued.user, issued.scope),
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
    tasks: BackgroundTasks,
) -> LoginCodeSent:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    email = normalize_email(str(body.email))
    try:
        message = await auth_service.request_login_code(session, email, ip, body.scope)
    except AppError as exc:
        if body.scope == "admin":
            await _log_failure(session, "login_code", email, exc, ip, ua)
        raise
    if body.scope == "admin":
        # Sent after the response: timing and SMTP errors must not reveal who is staff (D25).
        auth_service.log_admin_auth(
            session,
            "login_code",
            email,
            await _user(session, email),
            granted=message is not None,
            ip=ip,
            user_agent=ua,
            status_code=202,
        )
        await session.commit()
        if message is not None:
            tasks.add_task(_send_quietly, sender, message)
    elif message is not None:
        try:
            await sender.send(message)
        except OSError as exc:
            raise AppError(
                "EMAIL_UNAVAILABLE", "Email tidak dapat dikirim. Coba lagi sebentar.", 503
            ) from exc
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
async def verify(
    body: LoginVerifyRequest, request: Request, response: Response, session: SessionDep
) -> TokenRead:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    email = normalize_email(str(body.email))
    try:
        issued = await auth_service.verify_login_code(session, email, body.code, body.scope)
    except AppError as exc:
        if body.scope == "admin":
            await _log_failure(session, "login_failed", email, exc, ip, ua)
        raise
    if body.scope == "admin":
        auth_service.log_admin_auth(session, "login", email, issued.user, ip=ip, user_agent=ua)
        await session.commit()
    return await _token_response(session, response, issued)


async def _user(session: SessionDep, email: str) -> User | None:
    return (await session.exec(select(User).where(User.email == email))).first()


async def _log_failure(
    session: SessionDep, action: str, email: str, exc: AppError, ip: str | None, ua: str | None
) -> None:
    await session.rollback()
    auth_service.log_admin_auth(
        session,
        action,
        email,
        await _user(session, email),
        granted=False,
        ip=ip,
        user_agent=ua,
        status_code=exc.status_code,
        details={"code": exc.code},
    )
    await session.commit()


async def _send_quietly(sender: EmailSender, message: OutgoingEmail) -> None:
    try:
        await sender.send(message)
    except OSError:
        log.exception("could not send an admin login code email")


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
    summary="Log out this device (revokes its refresh token family, removes its push row)",
)
async def logout(
    response: Response,
    session: SessionDep,
    body: LogoutIn | None = None,
    petshop_refresh: Annotated[str | None, Cookie()] = None,
) -> None:
    await auth_service.logout(session, petshop_refresh, body.push_endpoint if body else None)
    response.delete_cookie(REFRESH_COOKIE, path=_COOKIE_PATH)


@router.get("/me", response_model=MeRead, summary="The logged-in user", responses=_errors)
async def me(user: CurrentUser, session: SessionDep, scope: TokenScope) -> MeRead:
    return await build_me(session, user, scope)
