"""My order history (P10): only my orders, status tabs, paging, timeline and resi."""

from datetime import timedelta

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.base import utcnow
from app.services import orders as order_service
from tests.factories import bearer, customer, pay, place_order, product, superadmin

pytestmark = pytest.mark.db
URL = "/api/v1/orders"


async def test_lists_only_my_orders_newest_first(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    me = await customer(session)
    other = await customer(session, "lain@example.com")
    _, [a, b] = await product(session, "Snack Ayam", [("OH-A", 20_000, 20), ("OH-B", 5_000, 20)])
    first = await place_order(session, me, [(a, 2), (b, 1)])
    second = await place_order(session, me, [(b, 3)])
    await place_order(session, other, [(a, 1)])

    res = await client.get(URL, headers=bearer(me, "shop"))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 2 and body["page"] == 1
    assert [o["number"] for o in body["items"]] == [second.number, first.number]
    row = body["items"][1]
    assert row["item_count"] == 3 and row["other_items"] == 1
    assert row["first_item"] == "Snack Ayam"
    assert row["total"] == first.total and row["status"] == "pending_payment"

    assert (await client.get(URL)).status_code == 401


async def test_status_tabs_and_paging(client: httpx.AsyncClient, session: AsyncSession) -> None:
    me = await customer(session)
    _, [v] = await product(session, variants=[("OH-C", 10_000, 50)])
    orders = [await place_order(session, me, [(v, 1)]) for _ in range(3)]
    await pay(session, orders[0])

    def group(name: str) -> dict[str, str]:
        return {"group": name}

    h = bearer(me, "shop")
    unpaid = (await client.get(URL, params=group("unpaid"), headers=h)).json()
    assert unpaid["total"] == 2
    processing = (await client.get(URL, params=group("processing"), headers=h)).json()
    assert [o["number"] for o in processing["items"]] == [orders[0].number]
    assert (await client.get(URL, params=group("done"), headers=h)).json()["total"] == 0
    assert (await client.get(URL, params=group("nope"), headers=h)).status_code == 422

    page2 = (await client.get(URL, params={"page": 2, "page_size": 2}, headers=h)).json()
    assert page2["total"] == 3 and len(page2["items"]) == 1
    assert page2["items"][0]["number"] == orders[0].number


async def test_overdue_unpaid_orders_expire_when_listed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """No worker on Render: the history page mustn't offer to pay a dead order (D9)."""
    me = await customer(session)
    _, [v] = await product(session, variants=[("OH-D", 10_000, 2)])
    order = await place_order(session, me, [(v, 2)])
    order.expires_at = utcnow() - timedelta(minutes=1)
    session.add(order)
    await session.commit()

    body = (await client.get(URL, headers=bearer(me, "shop"))).json()
    assert body["items"][0]["status"] == "expired"


async def test_detail_has_timeline_and_resi(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    me = await customer(session)
    admin = await superadmin(session)
    _, [v] = await product(session, variants=[("OH-E", 10_000, 5)])
    order = await place_order(session, me, [(v, 1)])
    await pay(session, order)
    order = await order_service.get_order(session, order.id, lock=True)
    await order_service.set_status(session, order, "processing", admin.id, "Dikemas")
    await order_service.ship(session, order, "jp123456789", None, admin.id, "catatan internal")
    await session.commit()

    body = (await client.get(f"{URL}/{order.id}", headers=bearer(me, "shop"))).json()
    assert body["resi"] == "JP123456789" and body["shipped_at"] is not None
    assert [e["to_status"] for e in body["timeline"]] == [
        "pending_payment",
        "paid",
        "processing",
        "shipped",
    ]
    # Staff notes and who made the change stay internal.
    assert "catatan internal" not in str(body) and "note" not in body["timeline"][0]

    listed = (await client.get(URL, headers=bearer(me, "shop"))).json()["items"][0]
    assert listed["resi"] == "JP123456789" and listed["status"] == "shipped"
