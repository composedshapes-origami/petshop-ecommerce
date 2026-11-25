"""The logged-in customer's own account (P9): profile and login email."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status

from app.api.v1.auth import build_me
from app.core.auth import CurrentUser, TokenScope
from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import AppError, ErrorResponse
from app.integrations.email import EmailSender, OutgoingEmail, get_email_sender
from app.schemas.account import EmailChangeRequest, EmailChangeVerify, ProfileIn
from app.schemas.auth import LoginCodeSent, MeRead
from app.services import account as account_service

router = APIRouter(prefix="/account", tags=["account"])
log = logging.getLogger(__name__)

_errors: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse},
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}


@router.patch(
    "/profile", response_model=MeRead, summary="Edit my name and phone", responses=_errors
)
async def update_profile(
    body: ProfileIn, user: CurrentUser, session: SessionDep, scope: TokenScope
) -> MeRead:
    user = await account_service.update_profile(session, user, body.name, body.phone)
    return await build_me(session, user, scope)


@router.post(
    "/email",
    response_model=LoginCodeSent,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a code to a new address (same answer if it's already in use)",
    responses=_errors,
)
async def request_email_change(
    body: EmailChangeRequest,
    user: CurrentUser,
    session: SessionDep,
    sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> LoginCodeSent:
    message = await account_service.request_email_change(session, user, str(body.new_email))
    if message is not None:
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
    "/email/verify",
    response_model=MeRead,
    summary="Enter the code; the email switches and this device stays logged in",
    responses=_errors,
)
async def verify_email_change(
    body: EmailChangeVerify,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    scope: TokenScope,
    tasks: BackgroundTasks,
    sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> MeRead:
    notice = await account_service.verify_email_change(
        session,
        user,
        str(body.new_email),
        body.code,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    tasks.add_task(_send_quietly, sender, notice)
    return await build_me(session, user, scope)


async def _send_quietly(sender: EmailSender, message: OutgoingEmail) -> None:
    try:
        await sender.send(message)
    except OSError:
        log.exception("could not send the email-changed notice")
