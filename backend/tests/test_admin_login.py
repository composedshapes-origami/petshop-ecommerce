"""/admin/masuk rules (D25, D27): scoped codes and sessions, no staff probing."""

import re

import httpx
import pytest
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.integrations.email import RecordingEmailSender
from app.models.activity import AdminActivity
from app.models.auth import LoginCode, User
from tests.factories import bearer, customer, staff, superadmin

pytestmark = pytest.mark.db

AUTH = "/api/v1/auth"
BRANDING = "/api/v1/admin/branding"


def code_of(mailbox: RecordingEmailSender) -> str:
    match = re.search(r"\b(\d{6})\b", mailbox.sent[-1].text)
    assert match
    return match.group(1)


async def ask(client: httpx.AsyncClient, email: str, scope: str = "admin") -> httpx.Response:
    return await client.post(f"{AUTH}/code", json={"email": email, "scope": scope})


async def verify(
    client: httpx.AsyncClient, email: str, code: str, scope: str = "admin"
) -> httpx.Response:
    return await client.post(f"{AUTH}/verify", json={"email": email, "code": code, "scope": scope})


async def actions(session: AsyncSession) -> list[tuple[str, str | None, bool]]:
    rows = (await session.exec(select(AdminActivity))).all()
    return [(r.action, r.user_email, r.granted) for r in rows if r.path is None]


async def test_active_staff_gets_a_code_and_an_admin_session(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    worker = await staff(session, {"branding": ["view"]})
    assert (await ask(client, worker.email)).status_code == 202
    res = await verify(client, worker.email, code_of(mailbox))
    assert res.status_code == 200, res.text
    assert res.json()["user"]["admin_session"] is True
    assert "branding" in res.json()["user"]["permissions"]
    h = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert (await client.get(BRANDING, headers=h)).status_code == 200
    # Refresh keeps the scope.
    fresh = await client.post(f"{AUTH}/refresh")
    assert fresh.json()["user"]["admin_session"] is True
    h = {"Authorization": f"Bearer {fresh.json()['access_token']}"}
    assert (await client.get(BRANDING, headers=h)).status_code == 200
    await client.post(f"{AUTH}/logout")
    logged = await actions(session)
    assert ("login_code", worker.email, True) in logged
    assert ("login", worker.email, True) in logged
    assert ("logout", worker.email, True) in logged


@pytest.mark.parametrize("kind", ["unknown", "customer", "suspended"])
async def test_everyone_else_gets_the_same_answer_and_no_email(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender, kind: str
) -> None:
    email = "orang@example.com"
    if kind == "customer":
        await customer(session, email)
    if kind == "suspended":
        await staff(session, {"branding": ["view"]}, email=email, status="suspended")
    good = await staff(session, email="ada@toko.id")
    same = await ask(client, good.email)
    mailbox.sent.clear()
    res = await ask(client, email)
    assert (res.status_code, res.json()) == (same.status_code, same.json())
    assert mailbox.sent == []
    # Rate limits behave the same too: a second try inside 60 s is refused for everyone.
    assert (await ask(client, email)).status_code == 429
    assert (await ask(client, good.email)).status_code == 429
    # Wrong guesses look the same as for a real code, and no user appears.
    wrong = await verify(client, email, "000000")
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "INVALID_CODE"
    if kind == "unknown":
        assert (await session.exec(select(User).where(User.email == email))).first() is None
    assert ("login_code", email, False) in await actions(session)
    assert ("login_failed", email, False) in await actions(session)


async def test_codes_cannot_be_swapped_between_pages(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    worker = await staff(session)
    await ask(client, worker.email, "admin")
    admin_code = code_of(mailbox)
    assert (await verify(client, worker.email, admin_code, "shop")).status_code == 400
    # The admin code still works on its own page: a wrong-page attempt doesn't burn it.
    assert (await verify(client, worker.email, admin_code, "admin")).status_code == 200

    await session.exec(LoginCode.__table__.delete())  # pyright: ignore  # clear the resend wait
    await session.commit()
    await ask(client, worker.email, "shop")
    assert (await verify(client, worker.email, code_of(mailbox), "admin")).status_code == 400


async def test_shop_login_never_opens_the_admin(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    owner = await superadmin(session)
    await ask(client, owner.email, "shop")
    res = await verify(client, owner.email, code_of(mailbox), "shop")
    assert res.status_code == 200
    me = res.json()["user"]
    assert me["admin_session"] is False and me["permissions"] == {} and me["is_superadmin"] is True
    h = {"Authorization": f"Bearer {res.json()['access_token']}"}
    r = await client.get(BRANDING, headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "ADMIN_LOGIN_REQUIRED"


async def test_customers_still_get_404_with_any_session(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await superadmin(session)
    shopper = await customer(session)
    for scope in ("shop", "admin"):
        assert (await client.get(BRANDING, headers=bearer(shopper, scope))).status_code == 404


async def test_staff_suspended_after_the_code_was_sent_cannot_log_in(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    worker = await staff(session)
    await ask(client, worker.email)
    code = code_of(mailbox)
    worker.staff_status = "suspended"
    session.add(worker)
    await session.commit()
    res = await verify(client, worker.email, code)
    assert res.status_code == 400 and res.json()["error"]["code"] == "INVALID_CODE"


async def test_email_failure_does_not_reveal_staff(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    worker = await staff(session)
    mailbox.fail = True
    assert (await ask(client, worker.email)).status_code == 202  # shop would answer 503
