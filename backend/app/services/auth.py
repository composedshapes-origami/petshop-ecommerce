"""Passwordless login (R20, D21) and token rotation (D17).

Services own the transaction: every public function here commits.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.ids import new_id
from app.core.security import (
    create_access_token,
    hash_login_code,
    hash_refresh_token,
    login_code_matches,
    new_login_code,
    new_refresh_token,
    normalize_email,
)
from app.integrations.email import EmailSender, login_code_email
from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class IssuedTokens:
    user: User
    access_token: str
    refresh_token: str


# ---------------------------------------------------------------- send code


async def request_login_code(
    session: AsyncSession, sender: EmailSender, email: str, ip: str | None
) -> None:
    """Create a code and email it. Same outcome whether or not the account exists."""
    s = get_settings()
    email = normalize_email(email)
    now = utcnow()
    hour_ago = now - timedelta(hours=1)

    last = (
        await session.exec(
            select(LoginCode.created_at)
            .where(LoginCode.email == email)
            .order_by(col(LoginCode.created_at).desc())
            .limit(1)
        )
    ).first()
    if last is not None:
        wait = s.login_code_resend_seconds - int((now - last).total_seconds())
        if wait > 0:
            raise _rate_limited(wait)

    per_email = (
        await session.exec(
            select(func.count())
            .select_from(LoginCode)
            .where(LoginCode.email == email, col(LoginCode.created_at) > hour_ago)
        )
    ).one()
    if per_email >= s.login_code_per_email_per_hour:
        raise _rate_limited(3600)

    if ip:
        per_ip = (
            await session.exec(
                select(func.count())
                .select_from(LoginCode)
                .where(LoginCode.ip == ip, col(LoginCode.created_at) > hour_ago)
            )
        ).one()
        if per_ip >= s.login_code_per_ip_per_hour:
            raise _rate_limited(3600)

    code = new_login_code()
    session.add(
        LoginCode(
            email=email,
            code_hash=hash_login_code(email, code),
            expires_at=now + timedelta(minutes=s.login_code_minutes),
            ip=ip,
            created_at=now,
        )
    )
    await session.commit()

    try:
        await sender.send(login_code_email(email, code, s.login_code_minutes))
    except OSError as exc:
        raise AppError(
            "EMAIL_UNAVAILABLE", "Email tidak dapat dikirim. Coba lagi sebentar.", 503
        ) from exc


def _rate_limited(retry_after: int) -> AppError:
    return AppError(
        "RATE_LIMITED",
        "Terlalu banyak permintaan. Coba lagi nanti.",
        429,
        {"retry_after": retry_after},
    )


# ---------------------------------------------------------------- verify code


async def verify_login_code(session: AsyncSession, email: str, code: str) -> IssuedTokens:
    """Check the newest code for this email; on success log in (creating the customer)."""
    s = get_settings()
    email = normalize_email(email)
    now = utcnow()

    login = (
        await session.exec(
            select(LoginCode)
            .where(LoginCode.email == email)
            .order_by(col(LoginCode.created_at).desc())
            .limit(1)
            .with_for_update()
        )
    ).first()

    # Only the newest code counts, so asking for a new one retires the old one.
    if login is None or login.consumed_at is not None:
        raise AppError("INVALID_CODE", "Kode salah atau sudah dipakai.", 400)
    if login.attempts >= s.login_code_max_attempts:
        raise AppError("CODE_LOCKED", "Terlalu banyak percobaan. Minta kode baru.", 400)
    if login.expires_at <= now:
        raise AppError("CODE_EXPIRED", "Kode sudah kedaluwarsa. Minta kode baru.", 400)

    if not login_code_matches(email, code, login.code_hash):
        login.attempts += 1
        session.add(login)
        await session.commit()
        left = max(0, s.login_code_max_attempts - login.attempts)
        if left == 0:
            raise AppError("CODE_LOCKED", "Terlalu banyak percobaan. Minta kode baru.", 400)
        raise AppError(
            "INVALID_CODE", "Kode salah atau sudah dipakai.", 400, {"attempts_left": left}
        )

    login.consumed_at = now
    session.add(login)

    user = await _get_or_create_user(session, email)
    if not user.is_active:
        await session.commit()
        raise AppError("ACCOUNT_DISABLED", "Akun ini dinonaktifkan.", 403)
    user.last_login_at = now
    session.add(user)

    return await _issue(session, user, family_id=new_id())


async def _get_or_create_user(session: AsyncSession, email: str) -> User:
    # ON CONFLICT keeps two simultaneous first logins from failing on the unique email.
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        insert(User)
        .values(id=new_id(), email=email, is_active=True)
        .on_conflict_do_nothing(index_elements=["email"])
    )
    return (await session.exec(select(User).where(User.email == email))).one()


# ---------------------------------------------------------------- tokens


async def _issue(session: AsyncSession, user: User, family_id: uuid.UUID) -> IssuedTokens:
    s = get_settings()
    now = utcnow()
    raw, token_hash = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id,
            token_hash=token_hash,
            expires_at=now + timedelta(days=s.refresh_token_days),
            created_at=now,
        )
    )
    await session.commit()
    return IssuedTokens(user=user, access_token=create_access_token(user.id), refresh_token=raw)


async def rotate_refresh_token(session: AsyncSession, raw: str) -> IssuedTokens:
    """Swap a refresh token for a new pair. Reusing an old token revokes its family."""
    now = utcnow()
    token = (
        await session.exec(
            select(RefreshToken)
            .where(RefreshToken.token_hash == hash_refresh_token(raw))
            .with_for_update()
        )
    ).first()
    if token is None:
        raise _unauthorized()
    if token.revoked_at is not None or token.replaced_at is not None:
        # Someone replayed an old token: assume theft, log out every session in the family.
        await _revoke_family(session, token.family_id, now)
        await session.commit()
        raise _unauthorized()
    if token.expires_at <= now:
        raise _unauthorized()

    user = await session.get(User, token.user_id)
    if user is None or not user.is_active:
        raise _unauthorized()

    token.replaced_at = now
    session.add(token)
    return await _issue(session, user, family_id=token.family_id)


async def logout(session: AsyncSession, raw: str | None) -> None:
    if not raw:
        return
    token = (
        await session.exec(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw))
        )
    ).first()
    if token is not None:
        await _revoke_family(session, token.family_id, utcnow())
        await session.commit()


async def _revoke_family(session: AsyncSession, family_id: uuid.UUID, now: datetime) -> None:
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(RefreshToken)
        .where(col(RefreshToken.family_id) == family_id, col(RefreshToken.revoked_at).is_(None))
        .values(revoked_at=now)
    )


def _unauthorized() -> AppError:
    return AppError("UNAUTHORIZED", "Sesi berakhir. Silakan masuk lagi.", 401)


# ---------------------------------------------------------------- roles


async def role_names(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    rows = await session.exec(
        select(Role.name)
        .join(UserRole, col(UserRole.role_id) == col(Role.id))
        .where(UserRole.user_id == user_id)
        .order_by(Role.name)
    )
    return list(rows.all())
