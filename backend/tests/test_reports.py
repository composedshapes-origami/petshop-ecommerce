"""Reports, best sellers, dashboard (A8, A9, A12) and Excel export (A10, D24)."""

import datetime as dt
import io

import httpx
import pytest
from openpyxl import load_workbook
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.excel import Col, build_xlsx, safe_text
from app.models.auth import User
from app.services import reports as report_service
from tests.factories import bearer, customer, pay, place_order, product, staff, superadmin

API = "/api/v1/admin"
UTC = dt.UTC


def at(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s).replace(tzinfo=UTC)


def test_wib_range_and_guards() -> None:
    start, end = report_service.wib_range(dt.date(2026, 11, 1), dt.date(2026, 11, 3))
    assert start == at("2026-10-31T17:00:00") and end == at("2026-11-03T17:00:00")
    with pytest.raises(Exception, match="sesudah"):
        report_service.wib_range(dt.date(2026, 11, 3), dt.date(2026, 11, 1))


def test_formula_injection_guard_and_money_cells() -> None:
    assert safe_text('=HYPERLINK("x")') == '\'=HYPERLINK("x")'
    assert safe_text("@cmd") == "'@cmd" and safe_text("Budi") == "Budi"
    data = build_xlsx(
        "T",
        [
            Col("Nama", lambda r: r[0]),
            Col("Total", lambda r: r[1], "money"),
            Col("Waktu", lambda r: r[2], "datetime"),
        ],
        [("=1+1", 125_000, at("2026-11-04T17:30:00"))],
    )
    ws = load_workbook(io.BytesIO(data)).active
    assert ws is not None
    assert [c.value for c in ws[1]] == ["Nama", "Total", "Waktu"]
    name, total, when = ws[2]
    assert name.value == "'=1+1" and name.data_type == "s"
    assert total.value == 125_000 and total.number_format == '"Rp" #,##0'
    assert when.value == dt.datetime(2026, 11, 5, 0, 30)  # WIB, no tzinfo


async def _sales_fixture(session: AsyncSession) -> tuple[User, list[object]]:
    owner = await superadmin(session)
    buyer = await customer(session)
    _, [a, b] = await product(session, variants=[("A-1", 10_000, 100), ("B-1", 50_000, 100)])
    # 3 Nov 23:30 WIB, 4 Nov 01:00 WIB, 4 Nov 01:00 WIB (refunded later), 10 Nov
    o1 = await place_order(session, buyer, [(a, 3)], shipping_cost=10_000)
    await pay(session, o1, at=at("2026-11-03T16:30:00"))
    o2 = await place_order(session, buyer, [(b, 1), (a, 1)], shipping_cost=10_000, discount=6_000)
    await pay(session, o2, at=at("2026-11-03T18:00:00"))
    o3 = await place_order(session, buyer, [(b, 2)], shipping_cost=0)
    await pay(session, o3, at=at("2026-11-03T18:00:00"))
    o4 = await place_order(session, buyer, [(a, 5)], shipping_cost=0)
    await pay(session, o4, at=at("2026-11-10T03:00:00"))
    return owner, [o1, o2, o3, o4]


@pytest.mark.db
async def test_sales_report_by_wib_day_with_refunds(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner, orders = await _sales_fixture(session)
    h = bearer(owner)
    r = await client.get(f"{API}/reports/sales?date_from=2026-11-03&date_to=2026-11-05", headers=h)
    assert r.status_code == 200, r.text
    days = {p["period"]: p for p in r.json()["points"]}
    assert list(days) == ["2026-11-03", "2026-11-04", "2026-11-05"]
    assert (days["2026-11-03"]["orders"], days["2026-11-03"]["revenue"]) == (1, 40_000)
    # 23:30 WIB on 3 Nov vs 01:00 WIB on 4 Nov: o2 (60k - 6k + 10k) and o3 (100k).
    assert (days["2026-11-04"]["orders"], days["2026-11-04"]["revenue"]) == (2, 164_000)
    assert days["2026-11-04"]["product_revenue"] == 154_000
    assert days["2026-11-04"]["discount"] == 6_000
    assert days["2026-11-05"]["orders"] == 0  # gaps are filled with zeros

    # Week and month buckets are checked before the refund below: it's booked on
    # the real current day, which would land inside these ranges on some dates.
    month = (
        await client.get(
            f"{API}/reports/sales?date_from=2026-11-01&date_to=2026-11-30&granularity=month",
            headers=h,
        )
    ).json()
    assert [p["period"] for p in month["points"]] == ["2026-11-01"]
    week = (
        await client.get(
            f"{API}/reports/sales?date_from=2026-11-03&date_to=2026-11-10&granularity=week",
            headers=h,
        )
    ).json()
    assert [p["period"] for p in week["points"]] == ["2026-11-02", "2026-11-09"]
    assert week["points"][1]["orders"] == 1

    # A refund is booked on the day it happens (today, WIB) as negative rows.
    today = report_service.today_wib()
    span = f"date_from=2026-11-01&date_to={max(today, dt.date(2026, 11, 30))}&granularity=month"
    before = (await client.get(f"{API}/reports/sales?{span}", headers=h)).json()["totals"]
    o3 = orders[2]
    refund = await client.post(
        f"{API}/orders/{o3.id}/refund",  # type: ignore[attr-defined]
        json={"note": "Barang rusak"},
        headers=h,
    )
    assert refund.status_code == 200
    after = (await client.get(f"{API}/reports/sales?{span}", headers=h)).json()["totals"]
    assert after["orders"] == before["orders"] - 1
    assert after["revenue"] == before["revenue"] - 100_000

    bad = await client.get(
        f"{API}/reports/sales?date_from=2026-11-05&date_to=2026-11-01", headers=h
    )
    assert bad.json()["error"]["code"] == "INVALID_RANGE"


@pytest.mark.db
async def test_best_sellers(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner, _ = await _sales_fixture(session)
    h = bearer(owner)
    base = f"{API}/reports/best-sellers?date_from=2026-11-01&date_to=2026-11-30"
    by_qty = (await client.get(f"{base}&level=variant", headers=h)).json()["items"]
    assert [(i["sku"], i["quantity"]) for i in by_qty] == [("A-1", 9), ("B-1", 3)]
    by_rev = (await client.get(f"{base}&level=variant&by=revenue", headers=h)).json()["items"]
    assert [i["sku"] for i in by_rev] == ["B-1", "A-1"]
    products = (await client.get(base, headers=h)).json()["items"]
    assert (
        len(products) == 1 and products[0]["quantity"] == 12 and products[0]["variant_id"] is None
    )


@pytest.mark.db
async def test_dashboard(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("D-1", 25_000, 6)])
    await pay(session, await place_order(session, buyer, [(v, 2)], shipping_cost=5_000))
    await place_order(session, buyer, [(v, 1)])
    d = (await client.get(f"{API}/dashboard", headers=bearer(owner))).json()
    assert (d["today_orders"], d["today_revenue"]) == (1, 55_000)
    assert d["month_orders"] == 1 and d["awaiting_processing"] == 1 and d["pending_payment"] == 1
    assert d["low_stock_variants"] == 1  # 3 left, threshold 5
    assert len(d["last_30_days"]) == 30


@pytest.mark.db
async def test_exports(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner, _ = await _sales_fixture(session)
    h = bearer(owner)
    await customer(session, "=cmd@example.com")
    paths = [
        "/products/export.xlsx",
        "/products/prices/export.xlsx",
        "/inventory/export.xlsx",
        "/orders/export.xlsx?status=paid",
        "/payments/export.xlsx",
        "/customers/export.xlsx",
        "/reports/sales/export.xlsx?date_from=2026-11-01&date_to=2026-11-30",
        "/reports/best-sellers/export.xlsx?date_from=2026-11-01&date_to=2026-11-30",
        "/activity/export.xlsx",
    ]
    for path in paths:
        r = await client.get(f"{API}{path}", headers=h)
        assert r.status_code == 200, (path, r.text[:200])
        assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
        assert r.headers["content-disposition"].endswith('-WIB.xlsx"')
        load_workbook(io.BytesIO(r.content))

    orders = load_workbook(
        io.BytesIO((await client.get(f"{API}/orders/export.xlsx?status=paid", headers=h)).content)
    ).active
    assert orders is not None and orders.max_row == 1 + 4  # the filter applies
    assert orders["H2"].number_format == '"Rp" #,##0' and isinstance(orders["H2"].value, int)
    people = load_workbook(
        io.BytesIO((await client.get(f"{API}/customers/export.xlsx?q=cmd", headers=h)).content)
    ).active
    assert people is not None and people["A2"].value == "'=cmd@example.com"


@pytest.mark.db
async def test_export_needs_the_export_permission(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    viewer = await staff(session, {"orders": ["view"], "reports": ["list"]})
    h = bearer(viewer)
    assert (await client.get(f"{API}/orders/export.xlsx", headers=h)).status_code == 403
    assert (await client.get(f"{API}/activity/export.xlsx", headers=h)).json()["error"][
        "code"
    ] == "SUPERADMIN_ONLY"
    exporter = await staff(session, {"orders": ["export"]}, email="export@toko.id")
    assert (
        await client.get(f"{API}/orders/export.xlsx", headers=bearer(exporter))
    ).status_code == 200
