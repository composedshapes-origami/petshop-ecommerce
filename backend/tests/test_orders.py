"""Orders, payments, customers (A4-A6, R18, D8, D9)."""

import httpx
import pytest
from pydantic import ValidationError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings, get_settings
from app.models.catalog import ProductVariant, StockMovement
from app.models.orders import PaymentNotification, SalesEvent
from app.models.vouchers import Voucher
from app.services import orders as order_service
from tests.factories import bearer, customer, pay, place_order, product, staff, superadmin

pytestmark = pytest.mark.db

API = "/api/v1/admin"


async def stock_of(session: AsyncSession, v: ProductVariant) -> int:
    await session.refresh(v)
    return v.stock


async def test_number_format(session: AsyncSession) -> None:
    n = await order_service.new_order_number(session)
    prefix, day, code = n.split("-")
    assert prefix == "PSH" and len(prefix) >= 3  # KiriminAja needs 3+ (D10)
    assert len(day) == 6 and day.isdigit() and len(code) == 4
    assert not set(code) & set("01OI")


async def test_number_uses_the_configured_prefix(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "order_number_prefix", "GUKMEO")
    n = await order_service.new_order_number(session)
    assert n.startswith("GUKMEO-") and len(n) == 18 <= 20


@pytest.mark.parametrize("prefix", ["PS", "psh", "PS1", "TOOLONG", "PS-H", ""])
def test_prefix_must_be_3_to_6_capital_letters(prefix: str) -> None:
    with pytest.raises(ValidationError):
        Settings(order_number_prefix=prefix)  # pyright: ignore[reportCallIssue]


async def test_full_lifecycle_and_history(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("AYM-1", 45_000, 10)])
    order = await place_order(session, buyer, [(v, 2)])
    assert await stock_of(session, v) == 8  # reserved at creation (D9)

    detail = (await client.get(f"{API}/orders/{order.id}", headers=h)).json()
    assert detail["status"] == "pending_payment" and detail["allowed_actions"] == ["cancel"]
    assert detail["total"] == 110_000 and detail["items"][0]["quantity"] == 2

    # Staff can't mark paid; only the webhook can (D8).
    r = await client.patch(f"{API}/orders/{order.id}/status", json={"to": "paid"}, headers=h)
    assert r.status_code == 422
    r = await client.patch(f"{API}/orders/{order.id}/status", json={"to": "processing"}, headers=h)
    assert r.json()["error"]["code"] == "INVALID_TRANSITION"

    await pay(session, order)
    events = (await session.exec(select(SalesEvent).where(SalesEvent.order_id == order.id))).all()
    assert [(e.quantity, e.gross, e.order_total) for e in events] == [(2, 90_000, 110_000)]

    r = await client.patch(
        f"{API}/orders/{order.id}/status", json={"to": "processing", "note": "Dikemas"}, headers=h
    )
    assert r.json()["allowed_actions"] == ["ship", "refund"]
    r = await client.post(f"{API}/orders/{order.id}/ship", json={"resi": "jp1234567890"}, headers=h)
    assert r.json()["status"] == "shipped" and r.json()["resi"] == "JP1234567890"
    r = await client.patch(
        f"{API}/orders/{order.id}/resi", json={"resi": "JP0000000001"}, headers=h
    )
    assert r.json()["resi"] == "JP0000000001"
    for step in ("delivered", "completed"):
        r = await client.patch(f"{API}/orders/{order.id}/status", json={"to": step}, headers=h)
        assert r.json()["status"] == step
    hist = [(x["from_status"], x["to_status"], x["source"]) for x in r.json()["history"]]
    assert hist == [
        (None, "pending_payment", "customer"),
        ("pending_payment", "paid", "webhook"),
        ("paid", "processing", "admin"),
        ("processing", "shipped", "admin"),
        ("shipped", "delivered", "admin"),
        ("delivered", "completed", "admin"),
    ]
    assert r.json()["history"][2]["user_email"] == owner.email
    assert await stock_of(session, v) == 8


async def test_cancel_releases_stock_and_voucher(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("AYM-2", 50_000, 5)])
    voucher = Voucher(code="HEMAT", name="Hemat", type="fixed", value=10_000)
    session.add(voucher)
    await session.commit()
    order = await place_order(session, buyer, [(v, 3)], discount=10_000, voucher=voucher)
    await session.refresh(voucher)
    assert voucher.used_count == 1 and await stock_of(session, v) == 2

    assert (
        await client.post(f"{API}/orders/{order.id}/cancel", json={"reason": "x"}, headers=h)
    ).status_code == 422
    r = await client.post(
        f"{API}/orders/{order.id}/cancel", json={"reason": "Pembeli minta batal"}, headers=h
    )
    assert r.json()["status"] == "cancelled" and r.json()["allowed_actions"] == []
    assert await stock_of(session, v) == 5
    await session.refresh(voucher)
    assert voucher.used_count == 0
    moves = (
        await session.exec(select(StockMovement.reason).where(StockMovement.order_id == order.id))
    ).all()
    assert sorted(moves) == ["cancel", "reserve"]
    again = await client.post(f"{API}/orders/{order.id}/cancel", json={"reason": "lagi"}, headers=h)
    assert again.json()["error"]["code"] == "INVALID_TRANSITION"


async def test_paid_orders_cannot_be_cancelled_but_can_be_refunded(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("AYM-3", 30_000, 4)])
    order = await place_order(session, buyer, [(v, 2)])
    await pay(session, order)
    r = await client.post(
        f"{API}/orders/{order.id}/cancel", json={"reason": "Batal saja"}, headers=h
    )
    assert r.json()["error"]["code"] == "INVALID_TRANSITION"
    r = await client.post(
        f"{API}/orders/{order.id}/refund",
        json={"note": "Refund via Midtrans", "restock": True},
        headers=h,
    )
    assert r.json()["status"] == "refunded"
    assert await stock_of(session, v) == 4  # returned goods
    rows = (await session.exec(select(SalesEvent).where(SalesEvent.order_id == order.id))).all()
    assert sum(e.quantity for e in rows) == 0 and sum(e.order_total for e in rows) == 0


async def test_paid_is_idempotent(session: AsyncSession) -> None:
    buyer = await customer(session)
    _, [v] = await product(session)
    order = await place_order(session, buyer, [(v, 1)])
    await pay(session, order)
    again = await order_service.get_order(session, order.id, lock=True)
    await order_service.apply_paid(session, again, method="qris")
    await session.commit()
    rows = (await session.exec(select(SalesEvent).where(SalesEvent.order_id == order.id))).all()
    assert len(rows) == 1


async def test_order_search_and_filters(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    budi = await customer(session, "budi@example.com")
    sari = await customer(session, "sari@example.com")
    _, [v] = await product(session, variants=[("AYM-4", 10_000, 50)])
    o1 = await place_order(session, budi, [(v, 1)])
    o2 = await place_order(session, sari, [(v, 5)])
    await pay(session, o2, method="bca_va")

    async def numbers(qs: str) -> list[str]:
        r = await client.get(f"{API}/orders?{qs}", headers=h)
        assert r.status_code == 200, r.text
        return [o["number"] for o in r.json()["items"]]

    assert await numbers("q=sari") == [o2.number]
    assert await numbers(f"q={o1.number[-4:]}") == [o1.number]
    assert await numbers("status=paid") == [o2.number]
    assert await numbers("payment_method=bca_va") == [o2.number]
    assert await numbers("sort=total_desc") == [o2.number, o1.number]
    listing = (await client.get(f"{API}/orders", headers=h)).json()
    assert {o["item_count"] for o in listing["items"]} == {1, 5}


async def test_packing_slip(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    _, [v] = await product(session)
    order = await place_order(session, await customer(session), [(v, 2)])
    slip = (await client.get(f"{API}/orders/{order.id}/packing-slip", headers=h)).json()
    assert slip["number"] == order.number and slip["ship_to"]["city"] == "Bekasi"
    assert slip["store_name"] == "Petshop" and slip["items"][0]["quantity"] == 2


async def test_payments_are_read_only(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    _, [v] = await product(session)
    order = await place_order(session, await customer(session), [(v, 1)])
    await pay(session, order, method="qris")
    session.add(
        PaymentNotification(
            order_id=order.id,
            order_number=order.number,
            transaction_status="settlement",
            signature_valid=True,
            result="applied",
            payload={"order_id": order.number},
        )
    )
    session.add(
        PaymentNotification(
            order_number="PS-FAKE",
            signature_valid=False,
            result="invalid_signature",
            payload={"order_id": "PS-FAKE"},
        )
    )
    await session.commit()
    page = (await client.get(f"{API}/payments?method=qris", headers=h)).json()
    assert page["total"] == 1 and page["items"][0]["order_number"] == order.number
    detail = (await client.get(f"{API}/payments/{page['items'][0]['id']}", headers=h)).json()
    assert [n["result"] for n in detail["notifications"]] == ["applied"]
    bad = (
        await client.get(f"{API}/payments/notifications?signature_valid=false", headers=h)
    ).json()
    assert [n["order_number"] for n in bad["items"]] == ["PS-FAKE"]
    for method in ("post", "patch", "delete"):
        r = await client.request(method, f"{API}/payments/{page['items'][0]['id']}", headers=h)
        assert r.status_code == 405


async def test_customer_database(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    budi = await customer(session, "budi@example.com")
    await customer(session, "baru@example.com")
    _, [v] = await product(session, variants=[("AYM-5", 100_000, 20)])
    for qty in (1, 2):
        await pay(session, await place_order(session, budi, [(v, qty)]))
    await place_order(session, budi, [(v, 1)])  # unpaid: not counted

    page = (await client.get(f"{API}/customers?sort=spend_desc", headers=h)).json()
    emails = [c["email"] for c in page["items"]]
    assert emails[0] == "budi@example.com" and owner.email not in emails  # staff aren't customers
    top = page["items"][0]
    assert (top["order_count"], top["total_spend"]) == (2, 340_000)
    detail = (await client.get(f"{API}/customers/{budi.id}", headers=h)).json()
    assert detail["average_order_value"] == 170_000 and len(detail["recent_orders"]) == 3
    assert (await client.get(f"{API}/customers?q=baru", headers=h)).json()["total"] == 1


async def test_order_permissions(client: httpx.AsyncClient, session: AsyncSession) -> None:
    viewer = await staff(session, {"orders": ["view"], "payments": ["view"]})
    h = bearer(viewer)
    _, [v] = await product(session)
    order = await place_order(session, await customer(session), [(v, 1)])
    assert (await client.get(f"{API}/orders/{order.id}", headers=h)).status_code == 200
    r = await client.post(
        f"{API}/orders/{order.id}/cancel", json={"reason": "tidak boleh"}, headers=h
    )
    assert r.status_code == 403
    assert (await client.get(f"{API}/customers", headers=h)).status_code == 403
    ok = await session.exec(select(StockMovement).where(col(StockMovement.order_id) == order.id))
    assert [m.reason for m in ok.all()] == ["reserve"]  # the refused cancel changed nothing
