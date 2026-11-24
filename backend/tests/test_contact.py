"""Contact form (P12): stored, emailed to the store, rate limited, honeypot."""

import httpx
import pytest
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.contact import ContactMessage
from tests.conftest import RecordingEmailSender
from tests.factories import bearer, superadmin

pytestmark = pytest.mark.db
ORIGIN = {"Origin": "http://localhost:3000"}
URL = "/api/v1/content/contact"
BODY = {
    "name": "Budi",
    "email": "Budi@Example.com",
    "phone": "0812 3456 7890",
    "message": "Apakah ada kibble untuk anak anjing?",
}


async def set_store_email(client: httpx.AsyncClient, session: AsyncSession, to: str) -> None:
    h = bearer(await superadmin(session))
    r = await client.put(
        "/api/v1/admin/content/settings", json={"contact_email": to}, headers={**h, **ORIGIN}
    )
    assert r.status_code == 200, r.text


async def send(client: httpx.AsyncClient, **over: str) -> httpx.Response:
    return await client.post(URL, json={**BODY, **over}, headers=ORIGIN)


async def test_message_is_stored_and_emailed_with_reply_to(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    await set_store_email(client, session, "toko@example.com")
    assert (await send(client)).status_code == 202
    [mail] = mailbox.sent
    assert mail.to == "toko@example.com"
    assert mail.reply_to == "budi@example.com"
    assert "kibble" in mail.text and "Budi" in mail.text
    row = (await session.exec(select(ContactMessage))).one()
    assert row.emailed and row.email == "budi@example.com"


async def test_honeypot_looks_like_success_but_does_nothing(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    await set_store_email(client, session, "toko@example.com")
    assert (await send(client, website="http://spam.example")).status_code == 202
    assert mailbox.sent == []
    assert (await session.exec(select(ContactMessage))).all() == []


async def test_no_store_email_means_unavailable(client: httpx.AsyncClient) -> None:
    r = await send(client)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "CONTACT_UNAVAILABLE"


async def test_rate_limit_per_sender(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    await set_store_email(client, session, "toko@example.com")
    for _ in range(3):
        assert (await send(client)).status_code == 202
    r = await send(client)
    assert r.status_code == 429 and r.json()["error"]["code"] == "RATE_LIMITED"
    assert len(mailbox.sent) == 3
    # another sender is not blocked by the first one's limit
    assert (await send(client, email="lain@example.com")).status_code == 202


async def test_failed_email_is_reported_but_the_message_is_kept(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    await set_store_email(client, session, "toko@example.com")
    mailbox.fail = True
    r = await send(client)
    assert r.status_code == 502 and r.json()["error"]["code"] == "CONTACT_SEND_FAILED"
    row = (await session.exec(select(ContactMessage))).one()
    assert not row.emailed


async def test_validation(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await set_store_email(client, session, "toko@example.com")
    for bad in (
        {"email": "bukan-email"},
        {"name": "B"},
        {"message": "pendek"},
        {"phone": "abc"},
        {"message": "x" * 2001},
    ):
        assert (await send(client, **bad)).status_code == 422, bad


async def test_other_origins_are_refused(client: httpx.AsyncClient) -> None:
    r = await client.post(URL, json=BODY, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
