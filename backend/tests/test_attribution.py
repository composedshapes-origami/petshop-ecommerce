"""First-party ad attribution on orders and the "Sumber Iklan" report (R26, D42, A21)."""

import datetime as dt
import uuid
from typing import Any

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.base import utcnow
from app.models.orders import Order
from app.schemas.attribution import AttributionIn
from app.services import attribution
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
    staff,
    superadmin,
)

API = "/api/v1/admin"
NOW = dt.datetime(2026, 11, 24, 5, 0, tzinfo=dt.UTC)


def att(**fields: Any) -> AttributionIn:
    return AttributionIn.model_validate(fields)


# ---------------------------------------------------------------- cleaning (no DB)


def test_bad_input_is_cleaned_never_refused() -> None:
    a = att(
        utm_source="  Facebook\x00 ",
        utm_medium="CPC",
        utm_campaign="x" * 300,
        gclid="abc<script>",
        fbclid="IwAR0_ok-1.2",
        landing_path="https://evil.example/x",
        first_seen_at="not a date",
        email="budi@example.com",  # unknown keys are dropped, so no PII sneaks in
    )
    assert (a.utm_source, a.utm_medium) == ("facebook", "cpc")
    assert a.utm_campaign == "x" * 100
    assert a.gclid is None and a.fbclid == "IwAR0_ok-1.2"
    assert a.landing_path is None and a.first_seen_at is None
    assert "email" not in a.model_dump()
    assert att(landing_path="/produk/biskuit?utm_source=x#top").landing_path == "/produk/biskuit"
    assert att(landing_path="//evil.example").landing_path is None


def test_first_touch_window() -> None:
    fresh = att(utm_source="tiktok", first_seen_at=(NOW - dt.timedelta(days=29)).isoformat())
    cols = attribution.columns(fresh, NOW)
    assert cols["utm_source"] == "tiktok" and cols["attributed_at"] == NOW - dt.timedelta(days=29)
    stale = att(utm_source="tiktok", first_seen_at=(NOW - dt.timedelta(days=31)).isoformat())
    future = att(utm_source="tiktok", first_seen_at=(NOW + dt.timedelta(hours=1)).isoformat())
    naive = att(utm_source="tiktok", first_seen_at="2026-11-20T10:00:00")
    assert attribution.columns(stale, NOW) == {}
    assert attribution.columns(future, NOW) == {}
    assert attribution.columns(naive, NOW) == {}
    assert attribution.columns(att(landing_path="/"), NOW) == {}  # no tags: direct
    assert attribution.columns(None, NOW) == {}
    assert attribution.columns(att(gclid="Cj0K"), NOW)["attributed_at"] == NOW


def test_click_ids_name_the_network() -> None:
    o = Order(number="X", user_id=uuid.uuid4(), gclid="Cj0K")
    assert (attribution.source_of(o), attribution.medium_of(o)) == ("google", "cpc")
    o.utm_source, o.utm_medium = "newsletter", "email"
    assert (attribution.source_of(o), attribution.medium_of(o)) == ("newsletter", "email")
    o2 = Order(number="Y", user_id=o.user_id, ttclid="E.C.P")
    assert attribution.source_of(o2) == "tiktok" and attribution.medium_of(o2) == "paid_social"
    o3 = Order(number="Z", user_id=o.user_id)
    assert (attribution.source_of(o3), attribution.medium_of(o3)) == ("(direct)", "(none)")
    assert attribution.read(o3) is None


# ---------------------------------------------------------------- checkout + admin detail


@pytest.mark.db
async def test_checkout_stores_attribution_and_admin_sees_it(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await set_origin(session)
    owner = await superadmin(session)
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("AT-1", 40_000, 5)])
    await fill_cart(client, buyer, [(v, 1)])
    seen = (utcnow() - dt.timedelta(days=2)).isoformat()
    res = await client.post(
        "/api/v1/checkout",
        json={
            "address": NEW_ADDRESS,
            "shipping": REGULAR,
            "attribution": {
                "utm_source": "Instagram",
                "utm_medium": "paid_social",
                "utm_campaign": "promo_1212",
                "utm_content": "reel_kucing",
                "fbclid": "IwAR0abc",
                "landing_path": "/produk/biskuit-ayam?utm_source=Instagram",
                "first_seen_at": seen,
            },
        },
        headers=bearer(buyer, "shop"),
    )
    assert res.status_code == 201, res.text
    order_id = res.json()["order"]["id"]
    assert "utm_source" not in res.json()["order"]  # the customer's view doesn't echo it

    detail = await client.get(f"{API}/orders/{order_id}", headers=bearer(owner))
    assert detail.status_code == 200, detail.text
    a = detail.json()["attribution"]
    assert (a["source"], a["medium"], a["campaign"]) == ("instagram", "paid_social", "promo_1212")
    assert a["utm_content"] == "reel_kucing" and a["fbclid"] == "IwAR0abc"
    assert a["landing_path"] == "/produk/biskuit-ayam"
    assert a["first_seen_at"] is not None


@pytest.mark.db
async def test_checkout_without_attribution_is_direct(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await set_origin(session)
    owner = await superadmin(session)
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("AT-2", 40_000, 5)])
    await fill_cart(client, buyer, [(v, 1)])
    stale = (utcnow() - dt.timedelta(days=40)).isoformat()
    res = await client.post(
        "/api/v1/checkout",
        json={
            "address": NEW_ADDRESS,
            "shipping": REGULAR,
            "attribution": {"utm_source": "google", "first_seen_at": stale, "junk": 1},
        },
        headers=bearer(buyer, "shop"),
    )
    assert res.status_code == 201, res.text
    detail = await client.get(f"{API}/orders/{res.json()['order']['id']}", headers=bearer(owner))
    assert detail.json()["attribution"] is None


# ---------------------------------------------------------------- report (A21)


async def _report_fixture(session: AsyncSession) -> None:
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("RP-1", 50_000, 100)])
    ig = {"utm_source": "instagram", "utm_medium": "paid_social", "utm_campaign": "promo_1212"}
    # 2 Nov 10:00 WIB, Instagram promo: 50k + 10k shipping
    o1 = await place_order(session, buyer, [(v, 1)], shipping_cost=10_000, attribution=ig)
    await pay(session, o1, at=dt.datetime(2026, 11, 2, 3, 0, tzinfo=dt.UTC))
    # 3 Nov, Instagram promo again: 100k + 0
    o2 = await place_order(session, buyer, [(v, 2)], shipping_cost=0, attribution=ig)
    await pay(session, o2, at=dt.datetime(2026, 11, 3, 3, 0, tzinfo=dt.UTC))
    # 3 Nov, Google Ads click with no UTM tags: 50k + 0
    o3 = await place_order(session, buyer, [(v, 1)], shipping_cost=0, attribution={"gclid": "Cj"})
    await pay(session, o3, at=dt.datetime(2026, 11, 3, 4, 0, tzinfo=dt.UTC))
    # 3 Nov, direct: 50k + 20k
    o4 = await place_order(session, buyer, [(v, 1)])
    await pay(session, o4, at=dt.datetime(2026, 11, 3, 5, 0, tzinfo=dt.UTC))
    # Never paid, and paid outside the range: neither counts.
    await place_order(session, buyer, [(v, 1)], attribution=ig)
    o6 = await place_order(session, buyer, [(v, 1)], attribution=ig)
    await pay(session, o6, at=dt.datetime(2026, 11, 20, 3, 0, tzinfo=dt.UTC))
    # Refunded: doesn't count.
    o7 = await place_order(session, buyer, [(v, 1)], attribution={"utm_source": "tiktok"})
    await pay(session, o7, at=dt.datetime(2026, 11, 3, 6, 0, tzinfo=dt.UTC))
    o7.status = "refunded"
    session.add(o7)
    await session.commit()


@pytest.mark.db
async def test_attribution_report(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    await _report_fixture(session)
    r = await client.get(
        f"{API}/reports/attribution?date_from=2026-11-01&date_to=2026-11-10", headers=bearer(owner)
    )
    assert r.status_code == 200, r.text
    body = r.json()
    keys = ("source", "medium", "campaign", "orders", "revenue")
    rows = [tuple(x[k] for k in keys) for x in body["rows"]]
    assert rows == [
        ("instagram", "paid_social", "promo_1212", 2, 160_000),
        ("(direct)", "(none)", None, 1, 70_000),
        ("google", "cpc", None, 1, 50_000),
    ]
    assert body["totals"]["orders"] == 4 and body["totals"]["revenue"] == 280_000
    assert body["totals"]["attributed_orders"] == 3
    ig = body["rows"][0]
    assert ig["average_order_value"] == 80_000 and ig["share"] == pytest.approx(160 / 280, 1e-3)

    bad = await client.get(
        f"{API}/reports/attribution?date_from=2026-11-10&date_to=2026-11-01", headers=bearer(owner)
    )
    assert bad.status_code == 422


@pytest.mark.db
async def test_attribution_report_needs_the_reports_permission(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    url = f"{API}/reports/attribution?date_from=2026-11-01&date_to=2026-11-10"
    gudang = await staff(session, {"inventory": ["list"]})
    assert (await client.get(url, headers=bearer(gudang))).status_code == 403
    finance = await staff(session, {"reports": ["list"]}, email="finance@toko.id")
    assert (await client.get(url, headers=bearer(finance))).status_code == 200
    buyer = await customer(session, "iseng@example.com")
    assert (await client.get(url, headers=bearer(buyer, "shop"))).status_code == 404
