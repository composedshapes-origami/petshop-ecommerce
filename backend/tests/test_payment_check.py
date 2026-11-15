"""Admin "Tes koneksi Midtrans" (A11): says what's wrong without revealing any key."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings
from app.integrations.midtrans import PaymentUnavailableError, key_kind
from app.integrations.midtrans import client as midtrans_client
from app.integrations.midtrans.client import MidtransGateway
from tests.factories import bearer, customer, superadmin

SB_SERVER = "SB-Mid-server-abc123"
URL = "/api/v1/admin/content/settings/payment-check"

Handler = Callable[[httpx.Request], httpx.Response]
REAL_CLIENT = httpx.AsyncClient  # before any test patches it


def gateway(
    monkeypatch: pytest.MonkeyPatch,
    handler: Handler,
    server_key: str | None = SB_SERVER,
    client_key: str | None = "SB-Mid-client-xyz",
    sandbox: bool = True,
) -> MidtransGateway:
    def fake_client(**kwargs: Any) -> httpx.AsyncClient:
        return REAL_CLIENT(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(midtrans_client.httpx, "AsyncClient", fake_client)
    settings = Settings(  # pyright: ignore[reportCallIssue]
        app_env="test",
        midtrans_server_key=server_key,
        midtrans_client_key=client_key,
        midtrans_sandbox=sandbox,
    )
    return MidtransGateway(settings)


def answer(status: int, body: dict[str, Any]) -> Handler:
    return lambda _req: httpx.Response(status, json=body)


def test_key_kind_reads_the_prefix_only() -> None:
    assert key_kind("SB-Mid-server-x", "server") == "sandbox"
    assert key_kind("Mid-server-x", "server") == "standard"
    assert key_kind("Mid-client-x", "server") == "unknown"
    assert key_kind("", "client") == "missing"
    assert key_kind(None, "client") == "missing"


async def test_accepted_key(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(404, json={"status_code": "404", "status_message": "Not found"})

    result = await gateway(monkeypatch, handler).check()
    assert result.auth_ok is True and result.hints == []
    assert (result.server_key, result.client_key, result.sandbox) == ("sandbox", "sandbox", True)
    # Only a status lookup for a made-up order on the sandbox; nothing is created.
    assert seen[0].method == "GET"
    assert seen[0].url.host == "api.sandbox.midtrans.com"
    assert "/v2/CEK-" in seen[0].url.path


async def test_refused_key_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    gw = gateway(
        monkeypatch,
        answer(401, {"status_code": "401", "status_message": "Unknown Merchant server_key/id"}),
    )
    result = await gw.check()
    assert result.auth_ok is False
    assert "ditolak" in result.message and "Unknown Merchant" in result.message
    assert SB_SERVER not in json.dumps(result.__dict__, default=str)


async def test_key_hints(monkeypatch: pytest.MonkeyPatch) -> None:
    # New accounts get Mid-… keys in sandbox too: that's fine, no warning.
    ok = await gateway(
        monkeypatch, answer(404, {}), server_key="Mid-server-a", client_key="Mid-client-b"
    ).check()
    assert ok.auth_ok is True and ok.hints == []
    assert (ok.server_key, ok.client_key) == ("standard", "standard")

    # An old-style sandbox key on a production server, and a missing client key.
    gw = gateway(monkeypatch, answer(401, {"status_code": "401"}), client_key=None, sandbox=False)
    result = await gw.check()
    assert any("SB-" in h and "production" in h for h in result.hints)
    assert any("MIDTRANS_CLIENT_KEY" in h for h in result.hints)

    # Something that isn't a Midtrans key at all (e.g. pasted with a label).
    odd = await gateway(monkeypatch, answer(401, {}), server_key="Server Key: x").check()
    assert odd.server_key == "unknown" and any("Mid-server-" in h for h in odd.hints)

    none = await gateway(monkeypatch, answer(404, {}), server_key=None).check()
    assert none.auth_ok is False and none.server_key == "missing"


async def test_unreachable_midtrans_is_not_called_a_bad_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def down(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route")

    result = await gateway(monkeypatch, down).check()
    assert result.auth_ok is None and "tidak bisa dihubungi" in result.message


async def test_last_snap_refusal_is_kept_then_cleared(monkeypatch: pytest.MonkeyPatch) -> None:
    replies = [
        httpx.Response(400, json={"error_messages": ["transaction_details.gross_amount wrong"]}),
        httpx.Response(201, json={"token": "t", "redirect_url": "https://x"}),
        httpx.Response(404, json={"status_code": "404"}),
    ]
    gw = gateway(monkeypatch, lambda _req: replies.pop(0))
    with pytest.raises(PaymentUnavailableError):
        await gw.create_snap({"x": 1})
    assert gw.last_snap_error is not None
    assert gw.last_snap_error.http_status == 400
    assert gw.last_snap_error.messages == ["transaction_details.gross_amount wrong"]

    await gw.create_snap({"x": 1})
    assert gw.last_snap_error is None
    assert (await gw.check()).last_snap_error is None


pytestmark_db = pytest.mark.db


@pytestmark_db
async def test_admin_endpoint(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    res = await client.post(URL, headers=bearer(owner))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["provider"] == "fake" and body["auth_ok"] is True
    assert body["last_snap_error"] is None

    # Shop sessions don't see admin routes at all (D25).
    shopper = await customer(session)
    assert (await client.post(URL, headers=bearer(shopper, scope="shop"))).status_code == 404
