"""Checkout: stock reservation and release, vouchers, Snap, expiry (R13-R16, D8, D9)."""

import asyncio
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.integrations.midtrans.fake import FakePaymentGateway
from app.models.auth import User
from app.models.base import utcnow
from app.models.cart import CartItem
from app.models.catalog import ProductVariant, StockMovement
from app.models.orders import Address, Order, OrderItem
from app.models.vouchers import Voucher, VoucherRedemption
from app.services.checkout import ENABLED_PAYMENTS, split_discount
from tests.factories import (
    NEW_ADDRESS,
    REGULAR,
    bearer,
    customer,
    fill_cart,
    pay,
    place_order,
    product,
    set_origin,
)

pytestmark = pytest.mark.db


def checkout_body(**extra: Any) -> dict[str, Any]:
    return {"address": NEW_ADDRESS, "shipping": REGULAR, **extra}


async def checkout(client: httpx.AsyncClient, user: User, **extra: Any) -> httpx.Response:
    return await client.post(
        "/api/v1/checkout", json=checkout_body(**extra), headers=bearer(user, "shop")
    )


async def stock_of(session: AsyncSession, v: ProductVariant) -> int:
    await session.refresh(v)
    return v.stock


async def voucher(session: AsyncSession, code: str, **fields: Any) -> Voucher:
    v = Voucher(
        code=code,
        name=code,
        type=fields.pop("type", "fixed"),
        value=fields.pop("value", 10_000),
        **fields,
    )
    session.add(v)
    await session.commit()
    return v


def test_split_discount_is_exact() -> None:
    import uuid

    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    lines = [(a, 30_000), (b, 20_000), (c, 50_000)]
    assert split_discount(10_001, lines, {a, b}) == [6_000, 4_001, 0]
    assert sum(split_discount(7, lines, {a, b, c})) == 7


async def test_checkout_reserves_stock_and_opens_snap(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    await set_origin(session)
    user = await customer(session)
    _, [a, b] = await product(session, variants=[("CO-A", 40_000, 5), ("CO-B", 15_000, 3)])
    await fill_cart(client, user, [(a, 2), (b, 1)])

    res = await checkout(client, user, save_address=True, note="Titip satpam")
    assert res.status_code == 201, res.text
    body = res.json()
    order = body["order"]
    assert order["status"] == "pending_payment"
    assert order["number"].startswith("PSH-")
    assert order["subtotal"] == 95_000 and order["shipping_cost"] == 11_000  # 750 g → 1 kg REG
    assert order["total"] == 106_000
    assert order["shipping_address"]["district"] == "Tebet"
    # The code books the pickup; the name is what the customer picked and sees again.
    assert (order["courier_service"], order["courier_service_name"]) == ("REG23", "JNE Reguler")
    assert body["payment"]["snap_token"].startswith("fake-")

    assert await stock_of(session, a) == 3 and await stock_of(session, b) == 2
    moves = (
        await session.exec(select(StockMovement).where(StockMovement.reason == "reserve"))
    ).all()
    assert {m.delta for m in moves} == {-2, -1} and all(m.order_id for m in moves)
    assert (await session.exec(select(CartItem))).all() == []  # cart cleared
    assert (await session.exec(select(Address).where(Address.user_id == user.id))).first()

    [snap] = gateway.snaps
    assert snap["enabled_payments"] == ENABLED_PAYMENTS
    assert snap["credit_card"] == {"secure": True}
    assert snap["transaction_details"] == {"order_id": order["number"], "gross_amount": 106_000}
    assert sum(d["price"] * d["quantity"] for d in snap["item_details"]) == 106_000
    assert 23 * 60 < snap["expiry"]["duration"] <= 24 * 60
    assert snap["callbacks"]["finish"].endswith(f"/checkout/bayar/{order['id']}")

    got = await client.get(f"/api/v1/orders/{order['id']}", headers=bearer(user, "shop"))
    assert got.json()["items"][0]["sku"] in ("CO-A", "CO-B")
    stranger = await customer(session, "lain@example.com")
    res = await client.get(f"/api/v1/orders/{order['id']}", headers=bearer(stranger, "shop"))
    assert res.status_code == 404


async def test_needs_a_ready_cart_and_an_address(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await set_origin(session)
    user = await customer(session)
    res = await checkout(client, user)
    assert res.json()["error"]["code"] == "CART_EMPTY"
    _, [v] = await product(session, variants=[("CO-S", 10_000, 2)])
    await fill_cart(client, user, [(v, 2)])
    res = await client.post(
        "/api/v1/checkout", json={"shipping": REGULAR}, headers=bearer(user, "shop")
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "ADDRESS_REQUIRED"
    # Stock dropped after it went into the cart: nothing is reserved, the cart says why.
    v.stock = 1
    session.add(v)
    await session.commit()
    res = await checkout(client, user)
    assert res.status_code == 409 and res.json()["error"]["code"] == "CART_CHANGED"
    assert await session.scalar(select(Order.id)) is None  # pyright: ignore[reportArgumentType]


async def test_shipping_price_comes_from_the_server(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await set_origin(session)
    user = await customer(session)
    _, [v] = await product(session, variants=[("CO-SH", 10_000, 2)])
    await fill_cart(client, user, [(v, 1)])
    bogus = {"tier": "regular", "courier_code": "jne", "service_code": "FREE"}
    res = await checkout(client, user, shipping=bogus)
    assert res.status_code == 409 and res.json()["error"]["code"] == "SHIPPING_OPTION_UNAVAILABLE"


async def test_saved_address(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await set_origin(session)
    user = await customer(session)
    saved = (
        await client.post("/api/v1/addresses", json=NEW_ADDRESS, headers=bearer(user, "shop"))
    ).json()
    _, [v] = await product(session, variants=[("CO-AD", 10_000, 2)])
    await fill_cart(client, user, [(v, 1)])
    res = await client.post(
        "/api/v1/checkout",
        json={"address_id": saved["id"], "shipping": REGULAR},
        headers=bearer(user, "shop"),
    )
    assert res.status_code == 201, res.text
    assert res.json()["order"]["shipping_address"]["recipient"] == "Budi Santoso"


async def test_last_item_goes_to_one_buyer_only(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """D9: two people buying the last pack must not both succeed."""
    await set_origin(session)
    _, [v] = await product(session, variants=[("CO-LAST", 25_000, 1)])
    buyers = [await customer(session, f"pembeli{n}@example.com") for n in range(2)]
    for b in buyers:
        await fill_cart(client, b, [(v, 1)])
    results = await asyncio.gather(*(checkout(client, b) for b in buyers))
    codes = sorted(r.status_code for r in results)
    assert codes == [201, 409], [r.text for r in results]
    assert await stock_of(session, v) == 0
    assert len((await session.exec(select(Order))).all()) == 1


async def test_voucher_at_checkout(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await set_origin(session)
    user = await customer(session)
    _, [v] = await product(session, variants=[("CO-V", 50_000, 10)])
    await voucher(session, "HEMAT10", type="percentage", value=10, max_discount=8_000)
    await fill_cart(client, user, [(v, 2)])

    quote = await client.post(
        "/api/v1/checkout/quote",
        json={"district_id": "2097", "shipping": REGULAR, "voucher_code": "hemat10"},
        headers=bearer(user, "shop"),
    )
    q = quote.json()
    assert (q["subtotal"], q["discount"], q["shipping_cost"], q["total"]) == (
        100_000,
        8_000,
        11_000,
        103_000,
    )
    assert q["voucher_code"] == "HEMAT10" and q["voucher_error"] is None

    res = await checkout(client, user, voucher_code="hemat10")
    assert res.status_code == 201, res.text
    order = res.json()["order"]
    assert order["discount"] == 8_000 and order["total"] == 103_000
    vch = (await session.exec(select(Voucher).where(Voucher.code == "HEMAT10"))).one()
    await session.refresh(vch)
    assert vch.used_count == 1
    shares = (await session.exec(select(OrderItem.discount_share))).all()
    assert sum(shares) == 8_000

    # per_customer_limit defaults to 1: the same customer can't use it again.
    await fill_cart(client, user, [(v, 1)])
    res = await checkout(client, user, voucher_code="HEMAT10")
    assert res.status_code == 422 and res.json()["error"]["code"] == "VOUCHER_LIMIT_REACHED"
    assert await stock_of(session, v) == 8  # the refused order reserved nothing


async def test_voucher_rules_at_checkout(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await set_origin(session)
    user = await customer(session)
    _, [v] = await product(session, variants=[("CO-R", 30_000, 20)])
    await voucher(session, "MIN200", min_subtotal=200_000)
    await voucher(session, "BARU", first_order_only=True)
    await voucher(session, "ONGKIR", type="free_shipping", value=0, max_discount=5_000)
    await voucher(
        session,
        "LEWAT",
        ends_at=utcnow() - timedelta(days=1),
        starts_at=utcnow() - timedelta(days=9),
    )

    await fill_cart(client, user, [(v, 1)])
    for code, error in (
        ("MIN200", "VOUCHER_MIN_SUBTOTAL"),
        ("LEWAT", "VOUCHER_EXPIRED"),
        ("NOPE", "VOUCHER_NOT_FOUND"),
    ):
        res = await checkout(client, user, voucher_code=code)
        assert res.status_code == 422 and res.json()["error"]["code"] == error, code

    res = await checkout(client, user, voucher_code="ONGKIR")
    order = res.json()["order"]
    assert order["shipping_cost"] == 11_000 and order["shipping_discount"] == 5_000
    assert order["total"] == 30_000 + 11_000 - 5_000

    # First-order vouchers stop working once the customer has a paid order.
    paid = await session.get(Order, order["id"])
    assert paid is not None
    await pay(session, paid)
    await fill_cart(client, user, [(v, 1)])
    res = await checkout(client, user, voucher_code="BARU")
    assert res.json()["error"]["code"] == "VOUCHER_FIRST_ORDER_ONLY"


async def test_voucher_guessing_is_rate_limited(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await set_origin(session)
    user = await customer(session)
    _, [v] = await product(session, variants=[("CO-RL", 30_000, 20)])
    await fill_cart(client, user, [(v, 1)])
    h = bearer(user, "shop")
    for n in range(20):
        q = await client.post(
            "/api/v1/checkout/quote", json={"voucher_code": f"TEBAK{n}"}, headers=h
        )
        assert q.json()["voucher_error"] == "VOUCHER_NOT_FOUND"
    q = await client.post("/api/v1/checkout/quote", json={"voucher_code": "TEBAK99"}, headers=h)
    assert q.status_code == 429


async def test_snap_down_keeps_the_order_and_retries(
    client: httpx.AsyncClient, session: AsyncSession, gateway: FakePaymentGateway
) -> None:
    await set_origin(session)
    user = await customer(session)
    _, [v] = await product(session, variants=[("CO-DN", 30_000, 3)])
    await fill_cart(client, user, [(v, 1)])
    gateway.down = True
    res = await checkout(client, user)
    assert res.status_code == 201 and res.json()["payment"]["snap_token"] is None
    gateway.down = False
    order_id = res.json()["order"]["id"]
    again = await client.post(f"/api/v1/orders/{order_id}/payment", headers=bearer(user, "shop"))
    token = again.json()["snap_token"]
    assert token.startswith("fake-")
    # Asking again returns the same token, not a second Snap transaction.
    again = await client.post(f"/api/v1/orders/{order_id}/payment", headers=bearer(user, "shop"))
    assert again.json()["snap_token"] == token and len(gateway.snaps) == 1


# ---------------------------------------------------------------- expiry backstop (D9)


async def overdue(session: AsyncSession, order: Order) -> None:
    order.expires_at = utcnow() - timedelta(minutes=1)
    session.add(order)
    await session.commit()


async def test_job_expires_and_releases(
    client: httpx.AsyncClient,
    session: AsyncSession,
    gateway: FakePaymentGateway,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await customer(session)
    _, [v] = await product(session, variants=[("EX-1", 20_000, 5)])
    vch = await voucher(session, "EXP")
    unopened = await place_order(session, user, [(v, 2)], voucher=vch, discount=10_000)
    settled = await place_order(session, user, [(v, 1)])
    waiting = await place_order(session, user, [(v, 1)])
    for o in (settled, waiting):  # these two reached Midtrans, so checkout gave them a token
        o.snap_token = f"fake-{o.number}"
    for o in (unopened, settled, waiting):
        await overdue(session, o)
    gateway.set(settled.number, f"{settled.total}.00", "settlement", "gopay")
    gateway.set(waiting.number, f"{waiting.total}.00", "pending", "bank_transfer")

    assert (await client.post("/api/v1/jobs/expire-orders")).status_code == 503
    monkeypatch.setattr(get_settings(), "jobs_secret", "rahasia-job")
    res = await client.post("/api/v1/jobs/expire-orders", headers={"Authorization": "Bearer salah"})
    assert res.status_code == 401
    # No Origin header: an outside scheduler calls this (exempt from the Origin check).
    res = await client.post(
        "/api/v1/jobs/expire-orders",
        headers={"Authorization": "Bearer rahasia-job", "Origin": ""},
    )
    assert res.json() == {"checked": 3, "expired": 2, "paid": 1}
    for o in (unopened, settled, waiting):
        await session.refresh(o)
    assert (unopened.status, settled.status, waiting.status) == ("expired", "paid", "expired")
    assert (
        gateway.transactions[waiting.number]["transaction_status"] == "expire"
    )  # closed at Midtrans
    assert await stock_of(session, v) == 5 - 1  # only the paid order keeps its stock
    red = (await session.exec(select(VoucherRedemption))).one()
    assert red.revoked_at is not None
    reasons = (
        await session.exec(
            select(StockMovement.reason).where(col(StockMovement.order_id).is_not(None))
        )
    ).all()
    assert sorted(reasons).count("release") == 2


async def test_payment_page_expires_lazily(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """No worker on Render: opening the order settles an overdue one."""
    user = await customer(session)
    _, [v] = await product(session, variants=[("EX-2", 20_000, 2)])
    order = await place_order(session, user, [(v, 2)])
    await overdue(session, order)
    body = (await client.get(f"/api/v1/orders/{order.id}", headers=bearer(user, "shop"))).json()
    assert body["status"] == "expired"
    assert await stock_of(session, v) == 2


async def test_checkout_frees_stock_held_by_overdue_orders(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await set_origin(session)
    hoarder = await customer(session, "lama@example.com")
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("EX-3", 20_000, 1)])
    await fill_cart(client, buyer, [(v, 1)])
    old = await place_order(session, hoarder, [(v, 1)])
    await overdue(session, old)
    cart = (await client.get("/api/v1/cart", headers=bearer(buyer, "shop"))).json()
    assert cart["lines"][0]["status"] == "out_of_stock"
    # Checkout runs the expiry backstop before giving up, so the buyer gets it.
    res = await checkout(client, buyer)
    assert res.status_code == 201, res.text
    await session.refresh(old)
    assert old.status == "expired"
