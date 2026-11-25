"""Customer account (P9): profile, and changing the login email with a code to the new address.

Services own the transaction: every public function here commits.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    hash_login_code,
    login_code_matches,
    new_login_code,
    normalize_email,
)
from app.integrations.email import OutgoingEmail, email_change_code_email, email_changed_notice
from app.models.auth import RefreshToken, User
from app.models.email_change import EmailChange
from app.services import auth as auth_service


def _now() -> datetime:
    return datetime.now(UTC)


def _bound(user_id: uuid.UUID, new_email: str) -> str:
    """What the code's HMAC is bound to: this user AND this new address."""
    return f"{user_id}:{normalize_email(new_email)}"


def _wrong(**details: int) -> AppError:
    return AppError("INVALID_CODE", "Kode salah atau sudah dipakai.", 400, dict(details))


async def update_profile(session: AsyncSession, user: User, name: str, phone: str) -> User:
    user.name = name or None
    user.phone = phone or None
    user.updated_at = _now()
    session.add(user)
    await session.commit()
    return user


def is_main_superadmin(user: User) -> bool:
    """The account named by SUPERADMIN_EMAIL. Its address is changed on the server only: the
    backend re-creates that address as a SUPERADMIN on every start (D22), so changing it here
    would hand full access back to the old inbox.
    """
    main = get_settings().superadmin_email
    return main is not None and normalize_email(user.email) == normalize_email(str(main))


async def request_email_change(
    session: AsyncSession, user: User, new_email: str
) -> OutgoingEmail | None:
    """Store a code and return the email to send to the NEW address.

    Same outcome whether or not that address already belongs to someone else: a code row is
    stored either way, and nothing is sent for a taken address, so this can't be used to
    find out who has an account (like login, D21).
    """
    s = get_settings()
    new_email = normalize_email(new_email)
    if is_main_superadmin(user):
        raise AppError(
            "EMAIL_CHANGE_MAIN",
            "Email SUPERADMIN utama diatur lewat SUPERADMIN_EMAIL di server.",
            403,
        )
    if new_email == user.email:
        raise AppError("SAME_EMAIL", "Itu sudah email akun Anda.", 422)

    now = _now()
    last = (
        await session.exec(
            select(EmailChange.created_at)
            .where(EmailChange.user_id == user.id)
            .order_by(col(EmailChange.created_at).desc())
            .limit(1)
        )
    ).first()
    if last is not None:
        wait = s.login_code_resend_seconds - int((now - last).total_seconds())
        if wait > 0:
            raise _rate_limited(wait)
    per_hour = (
        await session.exec(
            select(func.count())
            .select_from(EmailChange)
            .where(
                EmailChange.user_id == user.id,
                col(EmailChange.created_at) > now - timedelta(hours=1),
            )
        )
    ).one()
    if per_hour >= s.login_code_per_email_per_hour:
        raise _rate_limited(3600)

    taken = (await session.exec(select(User.id).where(User.email == new_email))).first()
    code = new_login_code()
    session.add(
        EmailChange(
            user_id=user.id,
            new_email=new_email,
            code_hash=hash_login_code(_bound(user.id, new_email), code),
            expires_at=now + timedelta(minutes=s.login_code_minutes),
            created_at=now,
        )
    )
    await session.commit()
    return None if taken else email_change_code_email(new_email, code, s.login_code_minutes)


def _rate_limited(retry_after: int) -> AppError:
    return AppError(
        "RATE_LIMITED",
        "Terlalu banyak permintaan. Coba lagi nanti.",
        429,
        {"retry_after": retry_after},
    )


async def verify_email_change(
    session: AsyncSession,
    user: User,
    new_email: str,
    code: str,
    *,
    ip: str | None = None,
    user_agent: str | None = None,
) -> OutgoingEmail:
    """Check the newest code for this user and address; on success switch the email.

    Returns the notice to send to the OLD address. This device stays logged in to the shop.
    For staff, every admin session ends and the change goes in the activity log (D27).
    """
    s = get_settings()
    new_email = normalize_email(new_email)
    now = _now()
    pending = (
        await session.exec(
            select(EmailChange)
            .where(EmailChange.user_id == user.id)
            .order_by(col(EmailChange.created_at).desc())
            .limit(1)
            .with_for_update()
        )
    ).first()
    if (
        pending is None
        or pending.consumed_at is not None
        or pending.new_email != new_email
        or is_main_superadmin(user)
    ):
        raise _wrong()
    if pending.attempts >= s.login_code_max_attempts:
        raise AppError("CODE_LOCKED", "Terlalu banyak percobaan. Minta kode baru.", 400)
    if pending.expires_at <= now:
        raise AppError("CODE_EXPIRED", "Kode sudah kedaluwarsa. Minta kode baru.", 400)
    if not login_code_matches(_bound(user.id, new_email), code, pending.code_hash):
        pending.attempts += 1
        session.add(pending)
        await session.commit()
        left = max(0, s.login_code_max_attempts - pending.attempts)
        if left == 0:
            raise AppError("CODE_LOCKED", "Terlalu banyak percobaan. Minta kode baru.", 400)
        raise _wrong(attempts_left=left)

    # Look up roles before changing anything: a query would flush the new email early, and a
    # clash on it has to surface at the commit below.
    roles = await auth_service.role_names(session, user.id)
    is_staff = bool(roles) or user.staff_status != "none"
    pending.consumed_at = now
    session.add(pending)
    old_email = user.email
    user.email = new_email
    user.updated_at = now
    session.add(user)
    if is_staff:
        with session.no_autoflush:
            await _end_admin_sessions(session, user.id, now)
        auth_service.log_admin_auth(
            session,
            "email_changed",
            old_email,
            user,
            ip=ip,
            user_agent=user_agent,
            details={"old_email": old_email, "new_email": new_email, "roles": roles},
        )
    try:
        await session.commit()
    except IntegrityError:
        # Someone took the address after the code was sent. Same answer as a wrong code.
        await session.rollback()
        raise _wrong() from None
    return email_changed_notice(old_email, new_email)


async def _end_admin_sessions(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> None:
    """Staff sign in to the admin again with the new address (D25)."""
    tokens = await session.exec(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.scope == "admin",
            col(RefreshToken.revoked_at).is_(None),
        )
    )
    for token in tokens.all():
        token.revoked_at = now
        session.add(token)
