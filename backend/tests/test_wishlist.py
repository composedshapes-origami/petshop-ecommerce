"""Server wishlist (P16, R7) and cards by ids for the wishlist page."""

import uuid

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.base import utcnow
from tests.factories import bearer, customer, product

pytestmark = pytest.mark.db
API = "/api/v1/wishlist"
ORIGIN = {"Origin": "http://localhost:3000"}


async def shopper(session: AsyncSession, email: str = "pelanggan@example.com") -> dict[str, str]:
    return {**bearer(await customer(session, email), "shop"), **ORIGIN}


async def test_needs_login(client: httpx.AsyncClient) -> None:
    assert (await client.get(API)).status_code == 401
    assert (await client.put(f"{API}/{uuid.uuid4()}", headers=ORIGIN)).status_code == 401


async def test_add_list_remove(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = await shopper(session)
    a, _ = await product(session, "Satu")
    b, _ = await product(session, "Dua")
    assert (await client.put(f"{API}/{a.id}", headers=h)).status_code == 204
    assert (await client.put(f"{API}/{a.id}", headers=h)).status_code == 204  # again: no error
    assert (await client.put(f"{API}/{b.id}", headers=h)).status_code == 204
    ids = (await client.get(API, headers=h)).json()["product_ids"]
    assert ids == [str(b.id), str(a.id)]  # newest first
    assert (await client.delete(f"{API}/{b.id}", headers=h)).status_code == 204
    assert (await client.get(API, headers=h)).json()["product_ids"] == [str(a.id)]


async def test_each_customer_has_their_own(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    mine = await shopper(session)
    theirs = await shopper(session, "lain@example.com")
    p, _ = await product(session)
    await client.put(f"{API}/{p.id}", headers=mine)
    assert (await client.get(API, headers=theirs)).json()["product_ids"] == []


async def test_hidden_products_cannot_be_added_and_drop_out(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await shopper(session)
    p, _ = await product(session)
    assert (await client.put(f"{API}/{uuid.uuid4()}", headers=h)).status_code == 404
    await client.put(f"{API}/{p.id}", headers=h)
    p.is_active = False
    session.add(p)
    await session.commit()
    assert (await client.get(API, headers=h)).json()["product_ids"] == []
    assert (await client.put(f"{API}/{p.id}", headers=h)).status_code == 404


async def test_merge_adds_guest_items_and_skips_unknown(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await shopper(session)
    saved, _ = await product(session, "Sudah")
    fresh, _ = await product(session, "Baru")
    gone, _ = await product(session, "Hilang")
    gone.deleted_at = utcnow()
    session.add(gone)
    await session.commit()
    await client.put(f"{API}/{saved.id}", headers=h)
    r = await client.post(
        f"{API}/merge",
        json={"product_ids": [str(fresh.id), str(saved.id), str(gone.id), str(uuid.uuid4())]},
        headers=h,
    )
    assert r.status_code == 200, r.text
    assert set(r.json()["product_ids"]) == {str(saved.id), str(fresh.id)}
    # merging the same list again changes nothing
    again = await client.post(
        f"{API}/merge", json={"product_ids": [str(fresh.id), str(saved.id)]}, headers=h
    )
    assert len(again.json()["product_ids"]) == 2


async def test_merge_is_capped(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = await shopper(session)
    too_many = [str(uuid.uuid4()) for _ in range(201)]
    r = await client.post(f"{API}/merge", json={"product_ids": too_many}, headers=h)
    assert r.status_code == 422


async def test_cards_by_ids_keeps_order_and_hides_unavailable(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    a, _ = await product(session, "Satu")
    b, _ = await product(session, "Dua")
    draft, _ = await product(session, "Draf")
    draft.is_active = False
    session.add(draft)
    await session.commit()
    r = await client.post(
        "/api/v1/catalog/products/by-ids",
        json={"ids": [str(b.id), str(draft.id), str(a.id), str(uuid.uuid4())]},
        headers=ORIGIN,
    )
    assert r.status_code == 200, r.text
    assert [c["name"] for c in r.json()] == ["Dua", "Satu"]
    too_many = {"ids": [str(uuid.uuid4()) for _ in range(61)]}
    assert (
        await client.post("/api/v1/catalog/products/by-ids", json=too_many, headers=ORIGIN)
    ).status_code == 422
