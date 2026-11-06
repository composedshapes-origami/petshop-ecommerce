"""Public catalog (P2-P5, P19, R5, R22): only live items, filters, sorts, no admin fields."""

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.catalog import Category
from tests.factories import product

pytestmark = pytest.mark.db
API = "/api/v1/catalog"


async def names(client: httpx.AsyncClient, **params: str | int) -> list[str]:
    r = await client.get(f"{API}/products", params=params)
    assert r.status_code == 200, r.text
    return [i["name"] for i in r.json()["items"]]


async def test_only_live_products_show(client: httpx.AsyncClient, session: AsyncSession) -> None:
    live, _ = await product(session, "Live Treat")
    draft, _ = await product(session, "Draft Treat")
    draft.is_active = False
    gone, _ = await product(session, "Deleted Treat")
    from app.models.base import utcnow

    gone.deleted_at = utcnow()
    session.add_all([draft, gone])
    await session.commit()
    assert await names(client) == ["Live Treat"]
    assert (await client.get(f"{API}/products/{draft.slug}")).status_code == 404
    assert (await client.get(f"{API}/products/{live.slug}")).status_code == 200


async def test_inactive_variants_and_cost_price_hidden(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    p, (a, b) = await product(session, "Dua Ukuran", [("A", 10_000, 5), ("B", 99_000, 5)])
    b.is_active = False
    a.cost_price = 4_000
    session.add_all([a, b])
    await session.commit()
    body = (await client.get(f"{API}/products/{p.slug}")).json()
    assert [v["sku"] for v in body["variants"]] == ["A"]
    assert "cost_price" not in body["variants"][0]
    assert body["max_price"] == 10_000


async def test_filters(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await product(session, "Snack Anjing", [("D1", 20_000, 5)])
    cat, _ = await product(session, "Snack Kucing", [("C1", 80_000, 0)])
    cat.pet_type = "cat"
    cat.brand = "Meowy"
    both, (bv,) = await product(session, "Mainan Umum", [("B1", 50_000, 3)])
    both.pet_type = "both"
    bv.compare_at_price = 75_000
    session.add_all([cat, both, bv])
    await session.commit()

    assert set(await names(client, pet_type="dog")) == {"Snack Anjing", "Mainan Umum"}
    assert set(await names(client, pet_type="cat")) == {"Snack Kucing", "Mainan Umum"}
    assert await names(client, brand="meowy") == ["Snack Kucing"]
    assert set(await names(client, in_stock="true")) == {"Snack Anjing", "Mainan Umum"}
    assert await names(client, on_sale="true") == ["Mainan Umum"]
    assert await names(client, min_price=60_000) == ["Snack Kucing"]
    assert set(await names(client, max_price=30_000)) == {"Snack Anjing"}
    assert await names(client, q="kucing") == ["Snack Kucing"]
    assert await names(client, q="D1") == ["Snack Anjing"]  # by SKU
    assert await names(client, q="%") == []  # LIKE wildcards are escaped


async def test_sorting_and_paging(client: httpx.AsyncClient, session: AsyncSession) -> None:
    for n, price in (("Murah", 5_000), ("Sedang", 50_000), ("Mahal", 500_000)):
        await product(session, n, [(n.upper(), price, 5)])
    assert await names(client, sort="price_asc") == ["Murah", "Sedang", "Mahal"]
    assert await names(client, sort="price_desc") == ["Mahal", "Sedang", "Murah"]
    r = await client.get(f"{API}/products", params={"page_size": 2, "page": 2})
    body = r.json()
    assert body["total"] == 3 and len(body["items"]) == 1


async def test_category_includes_children_and_hides_inactive(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    parent = Category(name="Makanan", slug="makanan")
    session.add(parent)
    await session.flush()
    child = Category(name="Treats", slug="treats", parent_id=parent.id)
    hidden = Category(name="Rahasia", slug="rahasia", is_active=False)
    session.add_all([child, hidden])
    await session.flush()
    await product(session, "Treat A", category_id=child.id)
    await product(session, "Rahasia A", category_id=hidden.id)
    assert await names(client, category="makanan") == ["Treat A"]
    assert await names(client, category="rahasia") == []
    assert "Rahasia A" not in await names(client)
    cats = (await client.get(f"{API}/categories")).json()
    assert {c["slug"]: c["product_count"] for c in cats} == {"makanan": 1, "treats": 1}


async def test_related_excludes_self(client: httpx.AsyncClient, session: AsyncSession) -> None:
    a, _ = await product(session, "Satu")
    await product(session, "Dua")
    other, _ = await product(session, "Kucing")
    other.pet_type = "cat"
    session.add(other)
    await session.commit()
    r = await client.get(f"{API}/products/{a.slug}/related")
    assert [i["name"] for i in r.json()] == ["Dua"]


async def test_facets(client: httpx.AsyncClient, session: AsyncSession) -> None:
    p, _ = await product(session, "Merek", [("M1", 10_000, 1)])
    p.brand = "Zeta"
    q, _ = await product(session, "Merek2", [("M2", 90_000, 1)])
    q.brand = "alpha"
    session.add_all([p, q])
    await session.commit()
    f = (await client.get(f"{API}/facets")).json()
    assert f["brands"] == ["alpha", "Zeta"]
    assert (f["min_price"], f["max_price"]) == (10_000, 90_000)


async def test_bad_filters_are_422(client: httpx.AsyncClient) -> None:
    assert (await client.get(f"{API}/products", params={"sort": "nope"})).status_code == 422
    assert (await client.get(f"{API}/products", params={"pet_type": "bird"})).status_code == 422
