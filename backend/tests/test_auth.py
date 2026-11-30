"""Passwordless login (R20, D21) and refresh rotation (D17)."""

import re
from datetime import timedelta
from typing import cast

import httpx
import pytest
from sqlalchemy import update
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.integrations.email import RecordingEmailSender
from app.models.auth import LoginCode, RefreshToken, User
from app.services.auth import utcnow
from tests.conftest import FRONTEND_ORIGIN

pytestmark = pytest.mark.db

EMAIL = "pelanggan@example.com"


def code_from(mailbox: RecordingEmailSender) -> str:
    match = re.search(r"\b(\d{6})\b", mailbox.sent[-1].text)
    assert match, "no 6-digit code in the email"
    return match.group(1)


async def send_code(client: httpx.AsyncClient, email: str = EMAIL) -> httpx.Response:
    return await client.post("/api/v1/auth/code", json={"email": email})


async def verify(client: httpx.AsyncClient, code: str, email: str = EMAIL) -> httpx.Response:
    return await client.post("/api/v1/auth/verify", json={"email": email, "code": code})


async def allow_resend(session: AsyncSession) -> None:
    """Pretend the 60-second resend wait has passed."""
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(LoginCode).values(created_at=utcnow() - timedelta(seconds=61))
    )
    await session.commit()


async def login(client: httpx.AsyncClient, mailbox: RecordingEmailSender) -> httpx.Response:
    assert (await send_code(client)).status_code == 202
    res = await verify(client, code_from(mailbox))
    assert res.status_code == 200, res.text
    return res


# ---------------------------------------------------------------- sending


async def test_code_is_emailed_and_only_its_hash_stored(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    res = await send_code(client)
    assert res.status_code == 202
    assert res.json() == {"status": "sent", "resend_after": 60, "expires_in": 600}
    assert mailbox.sent[-1].to == EMAIL
    code = code_from(mailbox)
    assert code in mailbox.sent[-1].subject

    stored = (await session.exec(select(LoginCode))).one()
    assert stored.code_hash != code
    assert code not in stored.code_hash
    assert len(stored.code_hash) == 64


async def test_same_answer_for_new_and_existing_accounts(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    await login(client, mailbox)  # EMAIL now has an account
    await allow_resend(session)
    existing = await send_code(client, EMAIL)
    new = await send_code(client, "baru@example.com")
    assert existing.status_code == new.status_code == 202
    assert existing.json() == new.json()


async def test_resend_waits_60_seconds(client: httpx.AsyncClient) -> None:
    assert (await send_code(client)).status_code == 202
    res = await send_code(client)
    assert res.status_code == 429
    body = res.json()["error"]
    assert body["code"] == "RATE_LIMITED"
    assert 0 < body["details"]["retry_after"] <= 60


async def test_five_codes_per_email_per_hour(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    for _ in range(5):
        assert (await send_code(client)).status_code == 202
        await allow_resend(session)
    res = await send_code(client)
    assert res.status_code == 429
    assert res.json()["error"]["details"]["retry_after"] == 3600


async def test_twenty_codes_per_ip_per_hour(client: httpx.AsyncClient) -> None:
    for i in range(20):
        assert (await send_code(client, f"user{i}@example.com")).status_code == 202
    assert (await send_code(client, "user20@example.com")).status_code == 429


async def test_email_failure_is_reported(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    mailbox.fail = True
    res = await send_code(client)
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "EMAIL_UNAVAILABLE"


async def test_invalid_email_is_rejected(client: httpx.AsyncClient) -> None:
    res = await send_code(client, "bukan-email")
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------- verifying


async def test_first_verify_creates_customer_and_logs_in(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    res = await login(client, mailbox)
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["user"]["email"] == EMAIL
    assert body["user"]["roles"] == []
    assert body["user"]["is_superadmin"] is False

    cookie = res.headers["set-cookie"]
    assert "petshop_refresh=" in cookie
    assert "HttpOnly" in cookie
    assert "Path=/api/v1/auth" in cookie
    assert "SameSite=lax" in cookie

    user = (await session.exec(select(User))).one()
    assert user.email == EMAIL
    assert user.last_login_at is not None


async def test_email_is_normalised(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    assert (await send_code(client, "  Pelanggan@Example.COM ")).status_code == 202
    res = await verify(client, code_from(mailbox), "PELANGGAN@example.com")
    assert res.status_code == 200
    assert res.json()["user"]["email"] == EMAIL


async def test_logging_in_twice_reuses_the_account(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    first = await login(client, mailbox)
    await allow_resend(session)
    second = await login(client, mailbox)
    assert first.json()["user"]["id"] == second.json()["user"]["id"]
    assert len((await session.exec(select(User))).all()) == 1


async def test_code_works_only_once(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    await send_code(client)
    code = code_from(mailbox)
    assert (await verify(client, code)).status_code == 200
    again = await verify(client, code)
    assert again.status_code == 400
    assert again.json()["error"]["code"] == "INVALID_CODE"


async def test_no_code_requested(client: httpx.AsyncClient) -> None:
    res = await verify(client, "123456")
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_CODE"


async def test_code_must_be_six_digits(client: httpx.AsyncClient) -> None:
    assert (await verify(client, "12345")).status_code == 422
    assert (await verify(client, "abcdef")).status_code == 422


async def test_wrong_codes_count_down_then_lock(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    await send_code(client)
    right = code_from(mailbox)
    wrong = "000000" if right != "000000" else "111111"
    for left in (4, 3, 2, 1):
        res = await verify(client, wrong)
        assert res.json()["error"] == {
            "code": "INVALID_CODE",
            "message": "Kode salah atau sudah dipakai.",
            "details": {"attempts_left": left},
        }
    fifth = await verify(client, wrong)
    assert fifth.json()["error"]["code"] == "CODE_LOCKED"
    # 5 wrong codes this minute from this IP: it waits, even with the right code (D49).
    sixth = await verify(client, right)
    assert sixth.status_code == 429
    assert sixth.json()["error"]["code"] == "RATE_LIMITED"
    # Burned: from another IP the right code still doesn't work.
    transport = cast(httpx.ASGITransport, client._transport)  # pyright: ignore[reportPrivateUsage]
    app = transport.app
    other = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("127.0.0.2", 123)),
        base_url="http://localhost",
        headers={"Origin": FRONTEND_ORIGIN},
    )
    async with other:
        assert (await verify(other, right)).json()["error"]["code"] == "CODE_LOCKED"


async def test_expired_code(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    await send_code(client)
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(LoginCode).values(expires_at=utcnow() - timedelta(seconds=1))
    )
    await session.commit()
    res = await verify(client, code_from(mailbox))
    assert res.json()["error"]["code"] == "CODE_EXPIRED"


async def test_new_code_retires_the_old_one(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    await send_code(client)
    old = code_from(mailbox)
    await allow_resend(session)
    await send_code(client)
    new = code_from(mailbox)
    if old != new:
        assert (await verify(client, old)).status_code == 400
    assert (await verify(client, new)).status_code == 200


async def test_disabled_account_cannot_log_in(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    await login(client, mailbox)
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(User).values(is_active=False)
    )
    await session.commit()
    await allow_resend(session)
    await send_code(client)
    res = await verify(client, code_from(mailbox))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "ACCOUNT_DISABLED"


# ---------------------------------------------------------------- tokens


async def test_me_needs_a_valid_access_token(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    bad = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401

    token = (await login(client, mailbox)).json()["access_token"]
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == EMAIL


async def test_refresh_rotates_the_cookie(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender, session: AsyncSession
) -> None:
    await login(client, mailbox)
    first = client.cookies.get("petshop_refresh")
    res = await client.post("/api/v1/auth/refresh")
    assert res.status_code == 200
    assert res.json()["access_token"]
    second = client.cookies.get("petshop_refresh")
    assert second and second != first

    tokens = (await session.exec(select(RefreshToken).order_by(col(RefreshToken.created_at)))).all()
    assert len(tokens) == 2
    assert tokens[0].replaced_at is not None
    assert tokens[0].family_id == tokens[1].family_id


async def test_reusing_an_old_refresh_token_revokes_the_family(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    await login(client, mailbox)
    stolen = client.cookies.get("petshop_refresh")
    assert stolen
    assert (await client.post("/api/v1/auth/refresh")).status_code == 200
    current = client.cookies.get("petshop_refresh")

    client.cookies.set("petshop_refresh", stolen, path="/api/v1/auth")
    replay = await client.post("/api/v1/auth/refresh")
    assert replay.status_code == 401

    # The legitimate, newer token is now dead too.
    assert current
    client.cookies.set("petshop_refresh", current, path="/api/v1/auth")
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_refresh_without_cookie(client: httpx.AsyncClient) -> None:
    res = await client.post("/api/v1/auth/refresh")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


async def test_logout_revokes_refresh(
    client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    await login(client, mailbox)
    cookie = client.cookies.get("petshop_refresh")
    assert cookie
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    client.cookies.set("petshop_refresh", cookie, path="/api/v1/auth")
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401
