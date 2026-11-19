"""Marketplace selling-price calculator (R23, A18)."""

import io
from datetime import date, timedelta

import httpx
import pytest
from openpyxl import load_workbook
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.models.catalog import Category
from app.services.pricing_math import FeeLine, backward, forward
from tests.factories import bearer, product, staff, superadmin

API = "/api/v1/admin/marketplace"

# The real Shopee order from requirements R23 (2026-11-19). Percentages on Rp136.000,
# the price after the seller's Rp2.250 voucher.
SHOPEE_LINES = [
    FeeLine("promo", "Biaya Layanan Promo XTRA+", percent_bp=650),
    FeeLine("shipping", "Estimasi Subtotal Ongkos Kirim"),
    FeeLine("free_shipping", "Biaya Gratis Ongkir XTRA", percent_bp=550),
    FeeLine("platform", "Biaya Administrasi", percent_bp=950),
    FeeLine("platform", "Biaya Proses Pesanan", fixed=1250),
    FeeLine("tax", "PPh 22"),
    FeeLine("additional_services", "Subtotal Biaya Layanan Tambahan"),
]


def test_shopee_order_forward() -> None:
    b = forward(138_250, SHOPEE_LINES, seller_voucher=2_250)
    assert b.base == 136_000
    assert [a.amount for a in b.lines] == [8_840, 0, 7_480, 12_920, 1_250, 0, 0]
    assert b.fees_total == 30_490
    assert b.estimated_payout == 105_510  # Estimasi Total Penghasilan
    assert b.final_payout == 105_510  # Biaya Penyesuaian 0 → Penghasilan Akhir


def test_shopee_order_backward() -> None:
    assert backward(105_510, SHOPEE_LINES, seller_voucher=2_250) == 138_250
    # price = V + (N + F) / (1 - r) = 2.250 + (105.510 + 1.250) / 0,785
    assert 2_250 + (105_510 + 1_250) / (1 - 0.215) == 138_250


def test_backward_is_the_lowest_price_that_reaches_the_target() -> None:
    for target in (1, 999, 50_001, 123_457, 9_999_999):
        for base_rule in ("after_seller_voucher", "price"):
            p = backward(target, SHOPEE_LINES, seller_voucher=1_000, base_rule=base_rule)
            got = forward(p, SHOPEE_LINES, seller_voucher=1_000, base_rule=base_rule)
            less = forward(p - 1, SHOPEE_LINES, seller_voucher=1_000, base_rule=base_rule)
            assert got.final_payout >= target > less.final_payout


def test_adjustment_rounding_caps_and_refusals() -> None:
    # The adjustment (Biaya Penyesuaian) comes after the estimate and is covered too.
    p = backward(105_510, SHOPEE_LINES, seller_voucher=2_250, adjustment=1_000)
    b = forward(p, SHOPEE_LINES, seller_voucher=2_250, adjustment=1_000)
    assert b.final_payout == b.estimated_payout - 1_000 >= 105_510
    # Rounding step: off by default, otherwise up to the next multiple.
    assert backward(105_510, SHOPEE_LINES, seller_voucher=2_250, rounding_step=500) == 138_500
    # A capped percentage acts as a fixed fee once the price passes the cap.
    capped = [FeeLine("free_shipping", "GO XTRA", percent_bp=550, cap=5_000)]
    p = backward(200_000, capped)
    assert forward(p, capped).lines[0].amount == 5_000 and p == 205_000
    # r >= 100 % can never be covered.
    with pytest.raises(AppError) as err:
        backward(
            1, [FeeLine("platform", "a", percent_bp=6_000), FeeLine("promo", "b", percent_bp=4_000)]
        )
    assert err.value.code == "RATE_TOO_HIGH"


SHOPEE_SET = {
    "platform": "shopee",
    "name": "Shopee Star, Makanan Hewan",
    "seller_program": "Gratis Ongkir XTRA + Promo XTRA+",
    "percent_base": "after_seller_voucher",
    "lines": [
        {"fee_group": "promo", "label": "Biaya Layanan Promo XTRA+", "percent_bp": 650},
        {"fee_group": "shipping", "label": "Estimasi Subtotal Ongkos Kirim"},
        {"fee_group": "free_shipping", "label": "Biaya Gratis Ongkir XTRA", "percent_bp": 550},
        {"fee_group": "platform", "label": "Biaya Administrasi", "percent_bp": 950},
        {"fee_group": "platform", "label": "Biaya Proses Pesanan", "fixed_amount": 1250},
        {"fee_group": "tax", "label": "PPh 22"},
    ],
}


@pytest.mark.db
async def test_fee_sets_and_quote_through_the_api(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    body = {**SHOPEE_SET, "effective_from": "2026-11-01"}
    res = await client.post(f"{API}/fee-sets", json=body, headers=h)
    assert res.status_code == 201, res.text
    fs = res.json()
    assert fs["total_rate_bp"] == 2_150 and fs["fixed_total"] == 1_250

    # Both directions of the acceptance example, with the breakdown.
    res = await client.post(
        f"{API}/pricing/quote",
        json={"fee_set_id": fs["id"], "price": 138_250, "seller_voucher": 2_250},
        headers=h,
    )
    q = res.json()
    assert (q["base"], q["fees_total"], q["estimated_payout"], q["final_payout"]) == (
        136_000,
        30_490,
        105_510,
        105_510,
    )
    assert next(line["label"] for line in q["lines"]) == "Biaya Layanan Promo XTRA+"
    res = await client.post(
        f"{API}/pricing/quote",
        json={"fee_set_id": fs["id"], "target_payout": 105_510, "seller_voucher": 2_250},
        headers=h,
    )
    assert res.json()["price"] == 138_250
    res = await client.post(
        f"{API}/pricing/quote",
        json={"fee_set_id": fs["id"], "price": 1, "target_payout": 1},
        headers=h,
    )
    assert res.status_code == 422

    # Total percentage of 100 % or more is refused on save.
    bad = {
        **body,
        "lines": [
            {"fee_group": "platform", "label": "x", "percent_bp": 9_999},
            {"fee_group": "promo", "label": "y", "percent_bp": 1},
        ],
    }
    res = await client.post(f"{API}/fee-sets", json=bad, headers=h)
    assert res.status_code == 422 and res.json()["error"]["code"] == "RATE_TOO_HIGH"

    # Update replaces the lines and is logged with before/after.
    res = await client.put(
        f"{API}/fee-sets/{fs['id']}", json={**body, "lines": body["lines"][:2]}, headers=h
    )
    assert res.status_code == 200 and len(res.json()["lines"]) == 2
    assert (await client.delete(f"{API}/fee-sets/{fs['id']}", headers=h)).status_code == 204
    assert (await client.get(f"{API}/fee-sets/{fs['id']}", headers=h)).status_code == 404


@pytest.mark.db
async def test_pricing_table_picks_dated_category_rates(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    food = Category(name="Makanan", slug="makanan")
    session.add(food)
    await session.flush()
    treats = Category(name="Treats", slug="treats", parent_id=food.id)
    session.add(treats)
    await session.commit()
    _, (v,) = await product(session, "Biskuit", [("BSK-1", 150_000, 5)], category_id=treats.id)
    _, (_nohpp,) = await product(session, "Mainan", [("MN-1", 20_000, 5)])
    v.cost_price = 84_342
    await session.commit()

    today = date.today()
    old = {
        **SHOPEE_SET,
        "name": "Lama",
        "effective_from": str(today - timedelta(days=60)),
        "lines": [{"fee_group": "platform", "label": "Admin", "percent_bp": 500}],
    }
    current = {
        **SHOPEE_SET,
        "effective_from": str(today - timedelta(days=1)),
        "category_id": str(food.id),
    }
    future = {**SHOPEE_SET, "name": "Nanti", "effective_from": str(today + timedelta(days=30))}
    for b in (old, current, future):
        assert (await client.post(f"{API}/fee-sets", json=b, headers=h)).status_code == 201

    params = {
        "platform": "shopee",
        "profit_mode": "amount",
        "profit_value": 21_168,
        "seller_voucher": 2_250,
    }
    res = await client.get(f"{API}/pricing", params=params, headers=h)
    assert res.status_code == 200, res.text
    rows = {r["sku"]: r for r in res.json()["items"]}
    shopee = rows["BSK-1"]["platforms"][0]
    # Parent category beats "all categories"; the future set isn't in effect yet.
    assert shopee["fee_set"]["name"] == SHOPEE_SET["name"]
    assert rows["BSK-1"]["target_payout"] == 84_342 + 21_168 == 105_510
    assert shopee["recommended_price"] == 138_250
    assert shopee["final_payout"] == 105_510 and shopee["profit"] == 21_168
    assert shopee["margin_bp"] == round(21_168 * 10_000 / 138_250)
    assert rows["MN-1"]["platforms"][0]["error"] == "NO_COST_PRICE"
    # Another day's rates: only the old set applied then.
    res = await client.get(
        f"{API}/pricing",
        params={**params, "as_of": str(today - timedelta(days=30))},
        headers=h,
    )
    assert {r["sku"]: r for r in res.json()["items"]}["BSK-1"]["platforms"][0]["fee_set"][
        "name"
    ] == "Lama"

    # Listed price below the recommendation → warning.
    res = await client.put(
        f"{API}/pricing/{v.id}/shopee/listed-price", json={"listed_price": 135_000}, headers=h
    )
    assert res.status_code == 200
    res = await client.get(f"{API}/pricing", params=params, headers=h)
    shopee = {r["sku"]: r for r in res.json()["items"]}["BSK-1"]["platforms"][0]
    assert shopee["listed_price"] == 135_000 and shopee["below_recommendation"] is True

    # Every platform without a platform filter; those without rates say so.
    res = await client.get(f"{API}/pricing", params={"q": "BSK"}, headers=h)
    plats = res.json()["items"][0]["platforms"]
    assert [p["platform"] for p in plats] == [
        "tiktok_shop",
        "shopee",
        "tokopedia",
        "blibli",
        "lazada",
    ]
    assert plats[0]["error"] == "NO_FEE_SET"

    # Excel export: one row per variant and platform, money as numbers.
    res = await client.get(f"{API}/pricing/export.xlsx", params=params, headers=h)
    assert res.status_code == 200
    ws = load_workbook(io.BytesIO(res.content)).active
    assert ws is not None
    rows_x = list(ws.iter_rows(values_only=True))
    header = list(rows_x[0])
    first = dict(zip(header, rows_x[1], strict=True))
    assert first["SKU"] == "BSK-1" and first["Harga rekomendasi"] == 138_250
    assert first["Di bawah rekomendasi"] == "Ya"


@pytest.mark.db
async def test_marketplace_permissions(client: httpx.AsyncClient, session: AsyncSession) -> None:
    viewer = await staff(session, {"marketplace": ["list"]})
    h = bearer(viewer)
    assert (await client.get(f"{API}/pricing", headers=h)).status_code == 200
    assert (await client.get(f"{API}/fee-sets", headers=h)).status_code == 200
    body = {**SHOPEE_SET, "effective_from": "2026-11-01"}
    assert (await client.post(f"{API}/fee-sets", json=body, headers=h)).status_code == 403
    assert (await client.get(f"{API}/pricing/export.xlsx", headers=h)).status_code == 403
    other = await staff(session, {"products": ["list"]}, email="cs@toko.id")
    assert (await client.get(f"{API}/pricing", headers=bearer(other))).status_code == 403
