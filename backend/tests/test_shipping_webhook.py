"""KiriminAja webhook receiver (D10)."""

from collections.abc import Iterator

import httpx
import pytest
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.models.shipping import ShippingNotification

URL = "/api/v1/shipping/kiriminaja/webhook"
KEY = "test-kiriminaja-key"

EVENT = {
    "method": "processed_packages",
    "data": [{"order_id": "PSH-261113-AB12", "awb": "KAJ0349032841922", "date": None}],
    "payment": {"payment_id": "PID-1", "amount": 11200, "status_code": 0},
    "packages": [
        {
            "awb": "KAJ0349032841922",
            "order_id": "PSH-261113-AB12",
            "service": "jne",
            "service_type": "REG23",
            "status": 105,
        }
    ],
}


@pytest.fixture
def api_key(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(get_settings(), "kiriminaja_api_key", KEY)
    yield


def kiriminaja(key: str = KEY) -> dict[str, str]:
    # Like the real sender: no Origin header, its own User-Agent.
    return {"Authorization": f"Bearer {key}", "User-Agent": "KiriminAja-Push-Services"}


@pytest.mark.db
async def test_event_is_logged_without_an_origin_header(
    client: httpx.AsyncClient, session: AsyncSession, api_key: None
) -> None:
    del client.headers["Origin"]
    r = await client.post(URL, json=EVENT, headers=kiriminaja())
    assert r.status_code == 200, r.text
    assert r.json() == {"status": True}
    row = (await session.exec(select(ShippingNotification))).one()
    assert row.event == "processed_packages"
    assert row.order_ids == ["PSH-261113-AB12"]
    assert row.awbs == ["KAJ0349032841922"]
    assert row.payload["payment"]["amount"] == 11200  # unknown fields are kept


@pytest.mark.db
@pytest.mark.parametrize("auth", [None, "Bearer wrong-key", KEY, f"Basic {KEY}"])
async def test_wrong_or_missing_key_is_refused_and_not_logged(
    client: httpx.AsyncClient, session: AsyncSession, api_key: None, auth: str | None
) -> None:
    del client.headers["Origin"]
    headers = {"Authorization": auth} if auth else {}
    r = await client.post(URL, json=EVENT, headers=headers)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "INVALID_WEBHOOK_AUTH"
    assert (await session.exec(select(ShippingNotification))).all() == []


@pytest.mark.db
async def test_key_is_checked_before_the_body_is_validated(
    client: httpx.AsyncClient, api_key: None
) -> None:
    del client.headers["Origin"]
    r = await client.post(URL, json={"data": "wrong shape"})
    assert r.status_code == 401


@pytest.mark.db
async def test_without_a_configured_key_nothing_is_accepted(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "kiriminaja_api_key", None)
    r = await client.post(URL, json=EVENT, headers={"Authorization": "Bearer "})
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "SHIPPING_NOT_CONFIGURED"


@pytest.mark.db
async def test_bad_body_with_the_right_key_is_422(
    client: httpx.AsyncClient, session: AsyncSession, api_key: None
) -> None:
    r = await client.post(URL, json={"data": []}, headers={"Authorization": f"Bearer {KEY}"})
    assert r.status_code == 422
    assert (await session.exec(select(ShippingNotification))).all() == []


@pytest.mark.db
async def test_get_answers_reachability_checks(client: httpx.AsyncClient) -> None:
    r = await client.get(URL)
    assert r.status_code == 200
    assert r.json() == {"status": True}
