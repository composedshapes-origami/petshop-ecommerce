"""Cart: guest preview, server cart, and the merge after login (R8, R12, D7)."""

import uuid

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.base import utcnow
from tests.factories import bearer, customer, fill_cart, product

pytestmark = pytest.mark.db

API = "/api/v1/cart"


def item(v: object, q: int) -> dict[str, object]:
    return {"variant_id": str(getattr(v, "id", v)), "quantity": q}


async def test_preview_is_public_and_fresh(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    _, [a, b, c] = await product(
        session, variants=[("PV-A", 30_000, 5), ("PV-B", 20_000, 2), ("PV-C", 10_000, 0)]
    )
    gone = uuid.uuid4()
    res = await client.post(
        f"{API}/preview",
        json={"items": [item(a, 2), item(a, 1), item(b, 5), item(c, 1), item(gone, 1)]},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    lines = {line["sku"] or "gone": line for line in body["lines"]}
    assert (
        lines["PV-A"]["quantity"] == 3 and lines["PV-A"]["status"] == "ok"
    )  # same variant adds up
    assert lines["PV-A"]["unit_price"] == 30_000 and lines["PV-A"]["line_total"] == 90_000
    assert lines["PV-B"]["status"] == "reduced" and lines["PV-B"]["quantity"] == 2
    assert lines["PV-C"]["status"] == "out_of_stock" and lines["PV-C"]["quantity"] == 0
    assert lines["gone"]["status"] == "unavailable"
    assert body["subtotal"] == 90_000 + 40_000 and body["ready"] is False
    assert body["weight_grams"] == 250 * 5


async def test_preview_hides_inactive_products(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    p, [v] = await product(session, variants=[("PV-OFF", 10_000, 5)])
    p.is_active = False
    session.add(p)
    await session.commit()
    body = (await client.post(f"{API}/preview", json={"items": [item(v, 1)]})).json()
    [line] = body["lines"]
    assert line["status"] == "unavailable" and line["product_slug"] is None


async def test_server_cart_needs_login(client: httpx.AsyncClient) -> None:
    assert (await client.get(API)).status_code == 401
    assert (await client.post(f"{API}/merge", json={"items": []})).status_code == 401


async def test_add_set_remove(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await customer(session)
    _, [v, empty] = await product(session, variants=[("SC-1", 15_000, 4), ("SC-0", 9_000, 0)])
    h = bearer(user, "shop")
    body = await fill_cart(client, user, [(v, 3)])
    assert body["item_count"] == 3
    # Adding more than stock caps at stock.
    body = (await client.post(f"{API}/items", json=item(v, 5), headers=h)).json()
    assert body["lines"][0]["quantity"] == 4
    # Out of stock can't be added (R4).
    res = await client.post(f"{API}/items", json=item(empty, 1), headers=h)
    assert res.status_code == 409 and res.json()["error"]["code"] == "OUT_OF_STOCK"
    # Setting above stock is refused so the page can say how many are left.
    res = await client.put(f"{API}/items/{v.id}", json={"quantity": 9}, headers=h)
    assert res.status_code == 409 and res.json()["error"]["details"]["stock"] == 4
    body = (await client.put(f"{API}/items/{v.id}", json={"quantity": 2}, headers=h)).json()
    assert body["subtotal"] == 30_000
    body = (await client.delete(f"{API}/items/{v.id}", headers=h)).json()
    assert body["lines"] == [] and body["ready"] is False


async def test_flags_a_price_change(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await customer(session)
    _, [v] = await product(session, variants=[("PC-1", 50_000, 5)])
    await fill_cart(client, user, [(v, 1)])
    v.price, v.updated_at = 55_000, utcnow()
    session.add(v)
    await session.commit()
    [line] = (await client.get(API, headers=bearer(user, "shop"))).json()["lines"]
    assert line["unit_price"] == 55_000 and line["price_changed_from"] == 50_000


async def test_merge_adds_caps_and_skips(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await customer(session)
    p_off, [off] = await product(session, name="Lama", variants=[("MG-OFF", 5_000, 9)])
    _, [a, b, c] = await product(
        session, variants=[("MG-A", 10_000, 10), ("MG-B", 20_000, 3), ("MG-C", 30_000, 0)]
    )
    await fill_cart(client, user, [(a, 4), (b, 2)])
    p_off.deleted_at = utcnow()
    session.add(p_off)
    await session.commit()

    res = await client.post(
        f"{API}/merge",
        json={"items": [item(a, 3), item(b, 2), item(c, 1), item(off, 1), item(uuid.uuid4(), 2)]},
        headers=bearer(user, "shop"),
    )
    assert res.status_code == 200, res.text
    body = res.json()
    qty = {line["sku"]: line["quantity"] for line in body["cart"]["lines"]}
    assert qty == {"MG-A": 7, "MG-B": 3}  # 4+3; 2+2 capped at stock 3
    reasons = {(a_["requested"], a_["quantity"], a_["reason"]) for a_ in body["adjustments"]}
    assert (4, 3, "reduced") in reasons
    assert (1, 0, "out_of_stock") in reasons
    assert sum(1 for a_ in body["adjustments"] if a_["reason"] == "unavailable") == 2
    assert body["cart"]["ready"] is True

    # Merging nothing (an empty guest cart) is harmless and returns the cart.
    again = await client.post(f"{API}/merge", json={"items": []}, headers=bearer(user, "shop"))
    assert again.json()["cart"]["item_count"] == 10 and again.json()["adjustments"] == []


async def test_merge_into_an_empty_account(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await customer(session, "baru@example.com")
    _, [v] = await product(session, variants=[("MG-NEW", 12_000, 50)])
    res = await client.post(
        f"{API}/merge", json={"items": [item(v, 99)]}, headers=bearer(user, "shop")
    )
    body = res.json()
    assert body["cart"]["lines"][0]["quantity"] == 50
    assert body["adjustments"][0]["reason"] == "reduced"


async def test_merge_rejects_silly_quantities(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await customer(session)
    res = await client.post(
        f"{API}/merge", json={"items": [item(uuid.uuid4(), 0)]}, headers=bearer(user, "shop")
    )
    assert res.status_code == 422
