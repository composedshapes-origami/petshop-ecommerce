"""Customer account (P9): profile, and changing the login email with a code to the new address."""

import datetime as dt
import re

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.ids import new_id
from app.models.activity import AdminActivity
from app.models.auth import RefreshToken, User
from app.models.email_change import EmailChange
from tests.conftest import RecordingEmailSender
from tests.factories import bearer, customer, staff, superadmin

pytestmark = pytest.mark.db
API = "/api/v1/account"
ORIGIN = {"Origin": "http://localhost:3000"}


async def shopper(
    session: AsyncSession, email: str = "pelanggan@example.com"
) -> tuple[User, dict[str, str]]:
    user = await customer(session, email)
    return user, {**bearer(user, "shop"), **ORIGIN}


def code_from(mailbox: RecordingEmailSender) -> str:
    match = re.search(r"\b(\d{6})\b", mailbox.sent[-1].text)
    assert match
    return match.group(1)


async def test_profile_needs_login(client: httpx.AsyncClient) -> None:
    r = await client.patch(f"{API}/profile", json={"name": "Budi"}, headers=ORIGIN)
    assert r.status_code == 401


async def test_profile_is_saved_and_can_be_cleared(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    _, h = await shopper(session)
    r = await client.patch(
        f"{API}/profile", json={"name": "  Budi Santoso ", "phone": "+6281234567890"}, headers=h
    )
    assert r.status_code == 200, r.text
    assert (r.json()["name"], r.json()["phone"]) == ("Budi Santoso", "+6281234567890")
    me = (await client.get("/api/v1/auth/me", headers=h)).json()
    assert me["name"] == "Budi Santoso"
    cleared = await client.patch(f"{API}/profile", json={"name": "", "phone": ""}, headers=h)
    assert cleared.json()["name"] is None and cleared.json()["phone"] is None


async def test_profile_validation(client: httpx.AsyncClient, session: AsyncSession) -> None:
    _, h = await shopper(session)
    for bad in ({"phone": "08123"}, {"phone": "+62 812 345"}, {"name": "x" * 121}, {"role": "a"}):
        assert (await client.patch(f"{API}/profile", json=bad, headers=h)).status_code == 422, bad


async def test_email_change_sends_the_code_to_the_new_address_and_switches(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    user, h = await shopper(session, "lama@example.com")
    r = await client.post(f"{API}/email", json={"new_email": "Baru@Example.com"}, headers=h)
    assert r.status_code == 202, r.text
    [mail] = mailbox.sent
    assert mail.to == "baru@example.com"  # the NEW address, normalised
    await session.refresh(user)
    assert user.email == "lama@example.com"  # nothing switches before the code

    ok = await client.post(
        f"{API}/email/verify",
        json={"new_email": "baru@example.com", "code": code_from(mailbox)},
        headers=h,
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["email"] == "baru@example.com"
    await session.refresh(user)
    assert user.email == "baru@example.com"
    # this device stays logged in, and the OLD address is told
    assert (await client.get("/api/v1/auth/me", headers=h)).json()["email"] == "baru@example.com"
    assert mailbox.sent[-1].to == "lama@example.com"
    assert "baru@example.com" in mailbox.sent[-1].text


async def test_wrong_code_counts_attempts_then_locks(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    user, h = await shopper(session, "lama@example.com")
    await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    good = code_from(mailbox)
    wrong = "000000" if good != "000000" else "111111"
    body = {"new_email": "baru@example.com", "code": wrong}
    first = await client.post(f"{API}/email/verify", json=body, headers=h)
    assert first.status_code == 400
    assert first.json()["error"]["code"] == "INVALID_CODE"
    assert first.json()["error"]["details"]["attempts_left"] == 4
    last = first
    for _ in range(4):
        last = await client.post(f"{API}/email/verify", json=body, headers=h)
    assert last.json()["error"]["code"] == "CODE_LOCKED"
    # even the right code is refused once locked
    locked = await client.post(
        f"{API}/email/verify", json={"new_email": "baru@example.com", "code": good}, headers=h
    )
    assert locked.json()["error"]["code"] == "CODE_LOCKED"
    await session.refresh(user)
    assert user.email == "lama@example.com"


async def test_code_is_bound_to_the_address_and_single_use(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    _, h = await shopper(session, "lama@example.com")
    await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    code = code_from(mailbox)
    other = await client.post(
        f"{API}/email/verify", json={"new_email": "lain@example.com", "code": code}, headers=h
    )
    assert other.status_code == 400  # a code for one address can't switch to another
    good = {"new_email": "baru@example.com", "code": code}
    assert (await client.post(f"{API}/email/verify", json=good, headers=h)).status_code == 200
    again = await client.post(f"{API}/email/verify", json=good, headers=h)
    assert again.status_code == 400  # single use


async def test_expired_code(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    _, h = await shopper(session, "lama@example.com")
    await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    row = (await session.exec(select(EmailChange))).one()
    row.expires_at = dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)
    session.add(row)
    await session.commit()
    r = await client.post(
        f"{API}/email/verify",
        json={"new_email": "baru@example.com", "code": code_from(mailbox)},
        headers=h,
    )
    assert r.json()["error"]["code"] == "CODE_EXPIRED"


async def test_taken_address_looks_the_same_but_sends_nothing(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    await customer(session, "dipakai@example.com")
    user, h = await shopper(session, "lama@example.com")
    r = await client.post(f"{API}/email", json={"new_email": "dipakai@example.com"}, headers=h)
    assert r.status_code == 202  # no hint that the address has an account
    assert mailbox.sent == []
    # and no code can ever work for it
    rows = (await session.exec(select(EmailChange))).all()
    assert len(rows) == 1
    guess = await client.post(
        f"{API}/email/verify",
        json={"new_email": "dipakai@example.com", "code": "123456"},
        headers=h,
    )
    assert guess.status_code == 400
    await session.refresh(user)
    assert user.email == "lama@example.com"


async def test_address_taken_after_the_code_was_sent(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    user, h = await shopper(session, "lama@example.com")
    await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    await customer(session, "baru@example.com")  # someone signs up with it in between
    r = await client.post(
        f"{API}/email/verify",
        json={"new_email": "baru@example.com", "code": code_from(mailbox)},
        headers=h,
    )
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_CODE"
    await session.refresh(user)
    assert user.email == "lama@example.com"


async def test_same_email_and_resend_wait_and_hourly_limit(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    _, h = await shopper(session, "lama@example.com")
    same = await client.post(f"{API}/email", json={"new_email": "LAMA@example.com"}, headers=h)
    assert same.status_code == 422 and same.json()["error"]["code"] == "SAME_EMAIL"
    assert (
        await client.post(f"{API}/email", json={"new_email": "a@example.com"}, headers=h)
    ).status_code == 202
    soon = await client.post(f"{API}/email", json={"new_email": "b@example.com"}, headers=h)
    assert soon.status_code == 429 and soon.json()["error"]["code"] == "RATE_LIMITED"
    # age the rows past the resend wait: only the hourly cap is left
    s = get_settings()
    rows = (await session.exec(select(EmailChange).order_by(col(EmailChange.created_at)))).all()
    for i in range(s.login_code_per_email_per_hour - 1):
        session.add(
            EmailChange(
                user_id=rows[0].user_id,
                new_email=f"x{i}@example.com",
                code_hash="0" * 64,
                expires_at=dt.datetime.now(dt.UTC),
                created_at=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=30),
            )
        )
    rows[0].created_at = dt.datetime.now(dt.UTC) - dt.timedelta(minutes=30)
    session.add(rows[0])
    await session.commit()
    capped = await client.post(f"{API}/email", json={"new_email": "c@example.com"}, headers=h)
    assert capped.status_code == 429


async def test_main_superadmin_cannot_change_email_here(
    client: httpx.AsyncClient,
    session: AsyncSession,
    mailbox: RecordingEmailSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    boss = await superadmin(session)
    monkeypatch.setattr(get_settings(), "superadmin_email", boss.email.upper())  # any case
    h = {**bearer(boss, "shop"), **ORIGIN}
    assert (await client.get("/api/v1/auth/me", headers=h)).json()["can_change_email"] is False
    r = await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "EMAIL_CHANGE_MAIN"
    assert mailbox.sent == []


async def test_a_code_stops_working_if_the_account_becomes_the_main_one(
    client: httpx.AsyncClient,
    session: AsyncSession,
    mailbox: RecordingEmailSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, h = await shopper(session, "lama@example.com")
    await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    monkeypatch.setattr(get_settings(), "superadmin_email", "lama@example.com")
    r = await client.post(
        f"{API}/email/verify",
        json={"new_email": "baru@example.com", "code": code_from(mailbox)},
        headers=h,
    )
    assert r.status_code == 400
    await session.refresh(user)
    assert user.email == "lama@example.com"


@pytest.mark.parametrize("kind", ["staff", "other_superadmin"])
async def test_staff_change_ends_admin_sessions_and_is_logged(
    client: httpx.AsyncClient,
    session: AsyncSession,
    mailbox: RecordingEmailSender,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    monkeypatch.setattr(get_settings(), "superadmin_email", "utama@example.com")
    if kind == "staff":
        worker = await staff(session, {"content": ["view"]})
    else:
        worker = await superadmin(session)  # a SUPERADMIN who isn't the main address
    old = worker.email
    for scope in ("admin", "shop"):
        session.add(
            RefreshToken(
                user_id=worker.id,
                family_id=new_id(),
                scope=scope,
                token_hash=scope.ljust(64, "0"),
                expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(days=1),
                created_at=dt.datetime.now(dt.UTC),
            )
        )
    await session.commit()
    h = {**bearer(worker, "shop"), **ORIGIN}
    sent = await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    assert sent.status_code == 202, sent.text
    ok = await client.post(
        f"{API}/email/verify",
        json={"new_email": "baru@example.com", "code": code_from(mailbox)},
        headers=h,
    )
    assert ok.status_code == 200, ok.text

    tokens = (await session.exec(select(RefreshToken))).all()
    for token in tokens:
        await session.refresh(token)
    revoked = {t.scope: t.revoked_at is not None for t in tokens}
    assert revoked == {"admin": True, "shop": False}
    [entry] = (
        await session.exec(select(AdminActivity).where(AdminActivity.action == "email_changed"))
    ).all()
    assert entry.user_email == old and entry.details
    assert entry.details["new_email"] == "baru@example.com"


async def test_customer_change_is_not_in_the_admin_log(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    _, h = await shopper(session, "lama@example.com")
    await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    await client.post(
        f"{API}/email/verify",
        json={"new_email": "baru@example.com", "code": code_from(mailbox)},
        headers=h,
    )
    assert (await session.exec(select(AdminActivity))).all() == []


async def test_other_origins_are_refused(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await customer(session)
    h = {**bearer(user, "shop"), "Origin": "https://evil.example"}
    r = await client.post(f"{API}/email", json={"new_email": "baru@example.com"}, headers=h)
    assert r.status_code == 403
