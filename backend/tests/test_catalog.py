"""Catalog admin (A1-A3): categories, products, variants, inventory."""

import asyncio

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.text import sanitize_html, slugify
from app.models.activity import AdminActivity
from app.models.catalog import StockMovement
from tests.factories import bearer, staff, superadmin

pytestmark = pytest.mark.db

API = "/api/v1/admin"


def test_sanitize_and_slug() -> None:
    dirty = (
        '<p onclick="x()">Hi<script>alert(1)</script>'
        '<a href="javascript:x">j</a><img src=x onerror=y></p>'
    )
    clean = sanitize_html(dirty)
    assert "script" not in clean and "onclick" not in clean and "onerror" not in clean
    assert "javascript" not in clean
    assert slugify("Biskuit Ayam & Keju 200 g!") == "biskuit-ayam-keju-200-g"
    assert slugify("Ćamilan Kûcing") == "camilan-kucing"


def product_body(
    name: str = "Biskuit Ayam", sku: str = "BSK-AYM-200", **extra: object
) -> dict[str, object]:
    return {
        "name": name,
        "description": "<p>Renyah.</p><script>x</script>",
        "brand": "Guk",
        "pet_type": "dog",
        "tags": ["Treats", "ayam"],
        "variants": [
            {
                "sku": sku,
                "name": "200 g",
                "price": 45000,
                "compare_at_price": 50000,
                "weight_grams": 220,
                "stock": 12,
                "low_stock_threshold": 3,
            },
            {
                "sku": f"{sku}-1KG",
                "name": "1 kg",
                "price": 180000,
                "weight_grams": 1050,
                "stock": 2,
            },
        ],
        **extra,
    }


async def test_category_tree_rules(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    food = (await client.post(f"{API}/categories", json={"name": "Makanan"}, headers=h)).json()
    assert food["slug"] == "makanan"
    treats = await client.post(
        f"{API}/categories",
        json={"name": "Treats", "parent_id": food["id"], "pet_type": "dog"},
        headers=h,
    )
    assert treats.status_code == 201
    third = await client.post(
        f"{API}/categories", json={"name": "Biskuit", "parent_id": treats.json()["id"]}, headers=h
    )
    assert third.json()["error"]["code"] == "CATEGORY_TOO_DEEP"
    dup = await client.post(
        f"{API}/categories", json={"name": "Makanan Lagi", "slug": "makanan"}, headers=h
    )
    assert dup.json()["error"]["code"] == "SLUG_TAKEN"
    auto = await client.post(f"{API}/categories", json={"name": "Makanan"}, headers=h)
    assert auto.json()["slug"] == "makanan-2"
    blocked = await client.delete(f"{API}/categories/{food['id']}", headers=h)
    assert blocked.json()["error"]["code"] == "CATEGORY_HAS_CHILDREN"
    listing = (await client.get(f"{API}/categories", headers=h)).json()
    assert [c["name"] for c in listing][:2] == ["Makanan", "Makanan"]


async def test_create_product_with_variants_and_opening_stock(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    r = await client.post(f"{API}/products", json=product_body(), headers=h)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["slug"] == "biskuit-ayam" and p["is_active"] is False  # drafts by default
    assert p["description"] == "<p>Renyah.</p>"  # sanitised on save (D30)
    assert p["tags"] == ["treats", "ayam"]
    assert [(v["sku"], v["stock"], v["is_low_stock"]) for v in p["variants"]] == [
        ("BSK-AYM-200", 12, False),
        ("BSK-AYM-200-1KG", 2, True),
    ]
    moves = (
        await session.exec(select(StockMovement).order_by(col(StockMovement.stock_after)))
    ).all()
    assert [(m.reason, m.delta) for m in moves] == [("restock", 2), ("restock", 12)]

    again = await client.post(f"{API}/products", json=product_body(sku="BSK-AYM-200"), headers=h)
    assert again.json()["error"]["code"] == "SKU_TAKEN"


async def test_variant_rules(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    bad = product_body()
    bad["variants"][0]["compare_at_price"] = 40000  # type: ignore[index]
    assert (await client.post(f"{API}/products", json=bad, headers=h)).status_code == 422
    p = (await client.post(f"{API}/products", json=product_body(), headers=h)).json()
    v1, v2 = p["variants"]
    r = await client.patch(f"{API}/products/variants/{v1['id']}", json={"price": 60000}, headers=h)
    assert r.json()["error"]["code"] == "INVALID_COMPARE_AT_PRICE"
    r = await client.patch(
        f"{API}/products/variants/{v1['id']}",
        json={"price": 60000, "clear_compare_at_price": True},
        headers=h,
    )
    assert r.json()["compare_at_price"] is None
    stock_edit = await client.patch(
        f"{API}/products/variants/{v1['id']}", json={"stock": 99}, headers=h
    )
    assert stock_edit.status_code == 422  # stock only via Inventory (D9)

    assert (
        await client.patch(f"{API}/products/{p['id']}", json={"is_active": True}, headers=h)
    ).status_code == 200
    assert (
        await client.delete(f"{API}/products/variants/{v2['id']}", headers=h)
    ).status_code == 204
    last = await client.patch(
        f"{API}/products/variants/{v1['id']}", json={"is_active": False}, headers=h
    )
    assert last.json()["error"]["code"] == "LAST_ACTIVE_VARIANT"
    gone = await client.delete(f"{API}/products/variants/{v1['id']}", headers=h)
    assert gone.json()["error"]["code"] == "LAST_VARIANT"


async def test_list_search_filters_and_sort(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    cat = (
        await client.post(
            f"{API}/categories", json={"name": "Kucing", "pet_type": "cat"}, headers=h
        )
    ).json()
    await client.post(f"{API}/products", json=product_body(), headers=h)
    await client.post(
        f"{API}/products",
        json=product_body(
            "Tuna Lezat",
            "TNA-01",
            pet_type="cat",
            category_id=cat["id"],
            is_active=True,
            tags=["ikan"],
        ),
        headers=h,
    )
    await client.post(
        f"{API}/products", json=product_body("Mainan 100%_Diskon", "MNN-01"), headers=h
    )

    async def names(qs: str) -> list[str]:
        r = await client.get(f"{API}/products?{qs}", headers=h)
        assert r.status_code == 200, r.text
        return [i["name"] for i in r.json()["items"]]

    assert await names("q=tuna") == ["Tuna Lezat"]
    assert await names("q=tna-01") == ["Tuna Lezat"]  # by SKU
    assert await names("q=ikan") == ["Tuna Lezat"]  # by tag
    assert await names("q=100%25_") == ["Mainan 100%_Diskon"]  # % and _ are literal
    assert await names("q=%25") == ["Mainan 100%_Diskon"]
    assert await names("q=' OR 1=1 --") == []
    assert await names("pet_type=cat") == ["Tuna Lezat"]  # cat + both; the others are dog
    assert await names(f"category_id={cat['id']}") == ["Tuna Lezat"]
    assert await names("is_active=true") == ["Tuna Lezat"]
    assert await names("sort=name") == ["Biskuit Ayam", "Mainan 100%_Diskon", "Tuna Lezat"]
    first = (await client.get(f"{API}/products?sort=price_asc&page_size=1", headers=h)).json()
    assert first["total"] == 3 and first["items"][0]["min_price"] == 45000
    assert first["items"][0]["total_stock"] == 14 and first["items"][0]["low_stock_variants"] == 1
    assert (await client.get(f"{API}/products?sort=bogus", headers=h)).status_code == 422


async def test_bulk_duplicate_and_soft_delete(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    p = (await client.post(f"{API}/products", json=product_body(), headers=h)).json()
    r = await client.post(
        f"{API}/products/bulk-active", json={"ids": [p["id"]], "is_active": True}, headers=h
    )
    assert r.json() == {"updated": 1}
    copy = (await client.post(f"{API}/products/{p['id']}/duplicate", headers=h)).json()
    assert copy["is_active"] is False and copy["slug"] == "biskuit-ayam-salinan"
    assert [v["sku"] for v in copy["variants"]] == ["BSK-AYM-200-COPY", "BSK-AYM-200-1KG-COPY"]
    assert all(v["stock"] == 0 for v in copy["variants"])
    assert (await client.delete(f"{API}/products/{p['id']}", headers=h)).status_code == 204
    assert (await client.get(f"{API}/products/{p['id']}", headers=h)).status_code == 404
    assert (await client.get(f"{API}/products", headers=h)).json()["total"] == 1


async def test_inventory_quick_edit_restock_and_history(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    p = (await client.post(f"{API}/products", json=product_body(), headers=h)).json()
    vid = p["variants"][0]["id"]
    r = await client.patch(f"{API}/inventory/{vid}", json={"stock": 7, "note": "Opname"}, headers=h)
    assert r.json()["stock"] == 7
    r = await client.post(
        f"{API}/inventory/{vid}/restock", json={"quantity": 5, "note": "PO-12"}, headers=h
    )
    assert r.json()["stock"] == 12
    hist = (await client.get(f"{API}/inventory/movements?variant_id={vid}", headers=h)).json()
    assert [(m["reason"], m["delta"], m["stock_after"]) for m in hist["items"]] == [
        ("restock", 5, 12),
        ("adjustment", -5, 7),
        ("restock", 12, 12),
    ]
    assert hist["items"][0]["user_email"] == owner.email
    low = (await client.get(f"{API}/inventory?low_stock=true", headers=h)).json()
    assert [i["sku"] for i in low["items"]] == ["BSK-AYM-200-1KG"]
    assert (
        await client.post(f"{API}/inventory/{vid}/restock", json={"quantity": 0}, headers=h)
    ).status_code == 422
    [log] = (
        await session.exec(
            select(AdminActivity).where(AdminActivity.path == f"{API}/inventory/{vid}")
        )
    ).all()
    assert log.before == {"stock": 12} and log.after == {"stock": 7}


async def test_concurrent_restocks_do_not_lose_updates(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    p = (await client.post(f"{API}/products", json=product_body(), headers=h)).json()
    vid = p["variants"][0]["id"]
    results = await asyncio.gather(
        *[
            client.post(f"{API}/inventory/{vid}/restock", json={"quantity": 1}, headers=h)
            for _ in range(5)
        ]
    )
    assert all(r.status_code == 200 for r in results)
    final = (await client.get(f"{API}/products/{p['id']}", headers=h)).json()
    assert final["variants"][0]["stock"] == 17


async def test_catalog_permissions_are_per_section(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    clerk = await staff(session, {"inventory": ["update"]})
    h = bearer(clerk)
    assert (await client.get(f"{API}/products", headers=h)).status_code == 403
    assert (await client.get(f"{API}/inventory", headers=h)).status_code == 200
    assert (
        await client.post(f"{API}/categories", json={"name": "X"}, headers=h)
    ).status_code == 403
