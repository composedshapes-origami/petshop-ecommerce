"""Midtrans notification: signature, Status API re-check, idempotency, each status (D8)."""

import hashlib
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings
from app.integrations.midtrans import signature, signature_ok
from app.integrations.midtrans.fake import FakePaymentGateway
from app.models.base import utcnow
from app.models.catalog import ProductVariant
from app.models.orders import Order, Payment, PaymentNotification, SalesEvent
from app.models.vouchers import Voucher, VoucherRedemption
from app.services import payment_status
from app.services.payment_status import method_of
from tests.factories import bearer, customer, place_order, product

URL = "/api/v1/payments/midtrans/notification"


def test_signature_is_sha512_of_the_four_fields() -> None:
    expected = hashlib.sha512(b"PSH-261113-AB12" + b"200" + b"125000.00" + b"kunci").hexdigest()
    assert signature("PSH-261113-AB12", "200", "125000.00", "kunci") == expected
    note = {
        "order_id": "PSH-261113-AB12",
        "status_code": "200",
        "gross_amount": "125000.00",
        "signature_key": expected,
    }
    assert signature_ok(note, "kunci")
    assert not signature_ok({**note, "gross_amount": "1.00"}, "kunci")
    assert not signature_ok({**note, "signature_key": None}, "kunci")
    assert not signature_ok(note, "kunci-lain")


def test_pasted_keys_lose_surrounding_whitespace() -> None:
    """A server key pasted with a trailing newline broke every webhook signature
    ("tanda tangan salah") while the Status API still accepted it."""
    settings = Settings(  # pyright: ignore[reportCallIssue]
        app_env="test",
        midtrans_server_key=" kunci\n",
        midtrans_client_key="klien\t",
        vapid_subject=" mailto:toko@example.com ",
        vapid_public_key="pub\n",
        vapid_private_key="priv\r\n",
    )
    assert settings.midtrans_server_key == "kunci"
    assert settings.midtrans_client_key == "klien"
    assert (settings.vapid_public_key, settings.vapid_private_key) == ("pub", "priv")
    assert settings.vapid_subject == "mailto:toko@example.com"
    sig = signature("PSH-261130-GVLD", "200", "92000.00", "kunci")
    note = {
        "order_id": "PSH-261130-GVLD",
        "status_code": "200",
        "gross_amount": "92000.00",
        "signature_key": sig,
    }
    assert signature_ok(note, settings.midtrans_server_key)


def test_method_names() -> None:
    assert method_of({"payment_type": "qris"}) == "qris"
    assert method_of({"payment_type": "bank_transfer", "va_numbers": [{"bank": "bni"}]}) == "bni_va"
    assert method_of({"payment_type": "bank_transfer", "permata_va_number": "8778"}) == "permata_va"
    assert method_of({"payment_type": "echannel"}) == "mandiri_bill"


pytestmark_db = pytest.mark.db


async def setup_order(session: AsyncSession, **kw: Any) -> tuple[Order, ProductVariant]:
    user = await customer(session)
    _, [v] = await product(session, variants=[("MT-1", 40_000, 5)])
    order = await place_order(session, user, [(v, 2)], **kw)
    return order, v


async def notify(client: httpx.AsyncClient, body: dict[str, Any]) -> httpx.Response:
    # Midtrans sends no Origin: the path is exempt from the Origin check (D30).
    return await client.post(URL, json=body, headers={"Origin": ""})


async def logs(session: AsyncSession) -> list[PaymentNotification]:
    return list(
        (
            await session.exec(
                select(PaymentNotification).order_by(col(PaymentNotification.received_at))
            )
        ).all()
    )


@pytestmark_db
async def test_settlement_marks_paid_once(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, _ = await setup_order(session)
    note = gateway.set(order.number, f"{order.total}.00", "settlement", "qris")
    res = await notify(client, note)
    assert res.status_code == 200, res.text
    await session.refresh(order)
    assert order.status == "paid" and order.payment_method == "qris" and order.paid_at
    events = (await session.exec(select(SalesEvent))).all()
    assert len(events) == 1

    # The same notification again (Midtrans retries) changes nothing.
    assert (await notify(client, note)).status_code == 200
    assert len((await session.exec(select(SalesEvent))).all()) == 1
    assert len((await session.exec(select(Payment))).all()) == 1
    assert [n.result for n in await logs(session)] == ["applied", "duplicate"]
    assert all(n.signature_valid and n.status_api_checked for n in await logs(session))


@pytestmark_db
async def test_bad_signature_is_refused_and_logged(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, _ = await setup_order(session)
    note = gateway.set(order.number, f"{order.total}.00", "settlement")
    res = await notify(client, {**note, "signature_key": "0" * 128})
    assert res.status_code == 401
    await session.refresh(order)
    assert order.status == "pending_payment"
    [log] = await logs(session)
    assert log.result == "invalid_signature" and not log.signature_valid


@pytestmark_db
async def test_the_status_api_wins_over_the_notification(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    """A signed 'settlement' while Midtrans itself still says pending: never trust the body."""
    order, _ = await setup_order(session)
    settled = gateway.set(order.number, f"{order.total}.00", "settlement")
    gateway.set(order.number, f"{order.total}.00", "pending", "bank_transfer")
    assert (await notify(client, settled)).status_code == 200
    await session.refresh(order)
    assert order.status == "pending_payment" and order.payment_method == "bca_va"
    payment = (await session.exec(select(Payment))).one()
    assert payment.va_number == "12345678901"


@pytestmark_db
async def test_amount_mismatch_is_not_paid(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, _ = await setup_order(session)
    note = gateway.set(order.number, "1000.00", "settlement")
    await notify(client, note)
    await session.refresh(order)
    assert order.status == "pending_payment"
    assert (await logs(session))[0].result == "amount_mismatch"


@pytestmark_db
async def test_instant_methods_get_15_minutes(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, _ = await setup_order(session)
    order.expires_at = utcnow() + timedelta(hours=24)
    session.add(order)
    await session.commit()
    note = gateway.set(order.number, f"{order.total}.00", "pending", "gopay")
    await notify(client, note)
    await session.refresh(order)
    assert order.expires_at is not None
    left = order.expires_at - utcnow()
    assert timedelta(minutes=13) < left <= timedelta(minutes=15)
    assert order.status == "pending_payment" and order.payment_method == "gopay"


@pytestmark_db
@pytest.mark.parametrize(
    ("status", "final", "reason"),
    [
        ("expire", "expired", "release"),
        ("cancel", "cancelled", "cancel"),
        ("deny", "cancelled", "cancel"),
    ],
)
async def test_closed_payments_release_stock_and_voucher(
    client: httpx.AsyncClient,
    session: AsyncSession,
    gateway: FakePaymentGateway,
    status: str,
    final: str,
    reason: str,
) -> None:
    v = Voucher(code="RILIS", name="Rilis", type="fixed", value=5_000)
    session.add(v)
    await session.commit()
    order, variant = await setup_order(session, voucher=v, discount=5_000)
    note = gateway.set(order.number, f"{order.total}.00", status, "credit_card")
    assert (await notify(client, note)).status_code == 200
    await session.refresh(order)
    await session.refresh(variant)
    await session.refresh(v)
    assert order.status == final
    assert variant.stock == 5 and v.used_count == 0
    assert (await session.exec(select(VoucherRedemption))).one().revoked_at is not None
    # Again: nothing more is released.
    await notify(client, note)
    await session.refresh(variant)
    assert variant.stock == 5


@pytestmark_db
async def test_card_capture_needs_an_accepted_fraud_check(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, _ = await setup_order(session)
    challenge = gateway.set(
        order.number, f"{order.total}.00", "capture", "credit_card", fraud_status="challenge"
    )
    await notify(client, challenge)
    await session.refresh(order)
    assert order.status == "pending_payment"
    accept = gateway.set(
        order.number, f"{order.total}.00", "capture", "credit_card", fraud_status="accept"
    )
    await notify(client, accept)
    await session.refresh(order)
    assert order.status == "paid" and order.payment_method == "credit_card"


@pytestmark_db
async def test_paid_after_expiry_is_flagged(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, _ = await setup_order(session)
    await notify(client, gateway.set(order.number, f"{order.total}.00", "expire"))
    await notify(client, gateway.set(order.number, f"{order.total}.00", "settlement"))
    await session.refresh(order)
    assert order.status == "expired"
    assert [n.result for n in await logs(session)] == ["applied", "paid_after_close"]


@pytestmark_db
async def test_unknown_order_and_gateway_down(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    stray = gateway.set("PSH-000000-ZZZZ", "1000.00", "settlement")
    assert (await notify(client, stray)).status_code == 200
    order, _ = await setup_order(session)
    note = gateway.set(order.number, f"{order.total}.00", "settlement")
    gateway.down = True
    assert (await notify(client, note)).status_code == 503  # Midtrans will retry
    gateway.down = False
    assert (await notify(client, note)).status_code == 200
    await session.refresh(order)
    assert order.status == "paid"
    assert [n.result for n in await logs(session)] == ["unknown_order", "error", "applied"]


@pytestmark_db
async def test_local_runs_can_simulate_a_payment(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    order, _ = await setup_order(session)
    user = await session.get(type(await customer(session, "x@example.com")), order.user_id)
    assert user is not None
    res = await client.post(
        f"/api/v1/dev/orders/{order.id}/simulate-payment",
        json={"status": "settlement", "payment_type": "shopeepay"},
        headers=bearer(user, "shop"),
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "paid" and res.json()["payment_method"] == "shopeepay"


@pytestmark_db
async def test_dashboard_test_pings_get_200(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    # Midtrans' "Test notification URL" button: a made-up order, not signed with our key.
    ping = {
        "order_id": "payment_notif_test_M856659551_023e26de-f",
        "status_code": "200",
        "gross_amount": "10000.00",
        "signature_key": "not-ours",
        "transaction_status": "settlement",
    }
    res = await notify(client, ping)
    assert res.status_code == 200 and res.json() == {"ok": True}
    [log] = await logs(session)
    assert log.result == "test" and not log.signature_valid and log.order_id is None


@pytestmark_db
async def test_payment_page_rechecks_a_lost_notification(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, v = await setup_order(session)
    user = await session.get(type(await customer(session, "y@example.com")), order.user_id)
    assert user is not None
    order.expires_at = utcnow() + timedelta(hours=24)  # as checkout sets it
    session.add(order)
    await session.commit()
    url = f"/api/v1/orders/{order.id}/payment"

    # No Snap token yet: nothing to ask Midtrans about.
    res = await client.post(url, headers=bearer(user, "shop"))
    assert res.status_code == 200 and res.json()["snap_token"]
    await session.refresh(order)
    assert order.status == "pending_payment" and order.snap_token

    # Paid at Midtrans, but the notification never arrived.
    gateway.set(order.number, f"{order.total}.00", "settlement", "gopay")
    payment_status._last_recheck.clear()  # pyright: ignore[reportPrivateUsage]
    res = await client.post(url, headers=bearer(user, "shop"))
    assert res.status_code == 200 and res.json()["snap_token"] is None
    await session.refresh(order)
    assert order.status == "paid" and order.payment_method == "gopay"
    assert await logs(session) == []  # not a notification

    # Throttled: a reload right after doesn't ask Midtrans again.
    other = await place_order(session, user, [(v, 1)])
    other.snap_token = "fake-x"
    session.add(other)
    await session.commit()
    calls = 0
    real_status = gateway.status

    async def counting(order_id: str) -> dict[str, Any] | None:
        nonlocal calls
        calls += 1
        return await real_status(order_id)

    gateway.status = counting  # type: ignore[method-assign]
    assert await payment_status.recheck(session, gateway, other.id) == "none"
    assert await payment_status.recheck(session, gateway, other.id) == "skipped"
    assert calls == 1


@pytestmark_db
async def test_unopened_overdue_order_expires_even_when_midtrans_is_down(
    session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    order, v = await setup_order(session)
    assert order.snap_token is None  # e.g. Midtrans refused the token at checkout
    order.expires_at = utcnow() - timedelta(minutes=1)
    session.add(order)
    await session.commit()
    gateway.down = True
    assert await payment_status.settle_overdue(session, gateway, order.id) == "expired"
    await session.refresh(order)
    await session.refresh(v)
    assert order.status == "expired" and v.stock == 5
