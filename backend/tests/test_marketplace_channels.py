"""Marketplace channels and one stock balance (R24, A19, D9, D40)."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.integrations import marketplaces
from app.integrations.marketplaces import ChannelListing
from app.integrations.marketplaces.fake import FakeMarketplaceChannel
from app.models.activity import AdminActivity
from app.models.catalog import Product, ProductVariant, StockMovement
from app.models.marketplace import MarketplaceConnection, MarketplaceOrder
from app.services import retention
from app.services.marketplace import forecast
from tests.factories import bearer, customer, pay, place_order, product, staff, superadmin

API = "/api/v1/admin/marketplace"


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, FakeMarketplaceChannel]]:
    monkeypatch.setattr(get_settings(), "marketplace_channels", "fake")
    marketplaces._fakes.clear()  # pyright: ignore[reportPrivateUsage]

    def fake(platform: str) -> FakeMarketplaceChannel:
        ch = marketplaces.get_marketplace_channel(platform)
        assert isinstance(ch, FakeMarketplaceChannel)
        return ch

    yield {p: fake(p) for p in ("shopee", "tokopedia", "lazada")}
    marketplaces._fakes.clear()  # pyright: ignore[reportPrivateUsage]


async def connect(client: httpx.AsyncClient, h: dict[str, str], platform: str) -> str:
    """Start connecting, then follow the platform's redirect back to our callback, like a
    browser. Returns where the callback sent the admin."""
    res = await client.post(f"{API}/channels/{platform}/connect", headers=h)
    assert res.status_code == 200, res.text
    url = urlsplit(str(res.json()["authorize_url"]))
    back = await client.get(f"{url.path}?{url.query}", headers={"Origin": ""})
    assert back.status_code == 303, back.text
    return back.headers["location"]


def test_forecast_dates() -> None:
    today = date(2026, 11, 19)
    # 28 sold in 28 days = 1 a day; stock 20, minimum 6 → 14 days; lead time 5 → reorder 28 Nov.
    f = forecast(20, 6, 28, 28, 5, today)
    assert f.stock_min_date == date(2026, 12, 3) and f.reorder_date == date(2026, 11, 28)
    assert forecast(5, 6, 28, 28, 5, today).stock_min_date == today  # already at the minimum
    assert forecast(20, 6, 0, 28, 5, today) == forecast(1, 0, 0, 28, None, today)  # no sales
    assert forecast(20, 6, 0, 28, 5, today).reorder_date is None
    assert forecast(20, 6, 10, 28, None, today).stock_min_date == today + timedelta(days=39)


@pytest.mark.db
async def test_connect_is_superadmin_only(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await superadmin(session)
    # No connector yet (open question 11): refused with an explanation.
    res = await client.post(f"{API}/channels/shopee/connect", headers=bearer(owner))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "MARKETPLACE_CONNECTOR_MISSING"
    channels = (await client.get(f"{API}/channels", headers=bearer(owner))).json()
    assert [c["platform"] for c in channels] == [
        "tiktok_shop",
        "shopee",
        "tokopedia",
        "blibli",
        "lazada",
    ]
    assert all(c["status"] == "not_connected" and c["connector_notes"] for c in channels)

    monkeypatch.setattr(get_settings(), "marketplace_channels", "fake")
    marketplaces._fakes.clear()  # pyright: ignore[reportPrivateUsage]
    manager = await staff(session, {"marketplace": ["list", "update"]})
    res = await client.post(f"{API}/channels/shopee/connect", headers=bearer(manager))
    assert res.status_code == 403 and res.json()["error"]["code"] == "SUPERADMIN_ONLY"
    h = bearer(owner)
    res = await client.post(f"{API}/channels/shopee/connect", headers=h)
    assert res.json()["mode"] == "oauth"
    url = urlsplit(str(res.json()["authorize_url"]))
    assert url.path == "/api/v1/marketplace/callback"
    # A made-up or missing state is refused, and lands back on the page with a code.
    bad = await client.get("/api/v1/marketplace/callback?code=fake-shopee&state=nope")
    assert bad.status_code == 303
    assert "connect_error=MARKETPLACE_STATE_INVALID" in bad.headers["location"]
    back = await client.get(f"{url.path}?{url.query}")
    assert back.headers["location"].endswith("/admin/marketplace?connected=shopee")
    # The state is single use.
    again = await client.get(f"{url.path}?{url.query}")
    assert "connect_error=MARKETPLACE_STATE_INVALID" in again.headers["location"]
    channels = (await client.get(f"{API}/channels", headers=h)).json()
    shopee = next(c for c in channels if c["platform"] == "shopee")
    assert shopee["status"] == "connected" and shopee["shop_name"] == "Toko Uji"
    assert next(c for c in channels if c["platform"] == "blibli")["connect_mode"] == "credentials"
    conn = (
        await session.exec(
            select(MarketplaceConnection).where(MarketplaceConnection.platform == "shopee")
        )
    ).one()
    assert conn.secrets_enc and "fake-token" not in conn.secrets_enc  # encrypted at rest
    assert conn.connected_by == owner.id and conn.oauth_state_hash is None
    log = (
        await session.exec(
            select(AdminActivity).where(
                AdminActivity.entity == "marketplace_connection",
                AdminActivity.method == "GET",
            )
        )
    ).one()
    assert log.user_id == owner.id and log.details == {"platform": "shopee"}

    # Blibli: no redirect, the seller's API key instead, never logged.
    res = await client.post(f"{API}/channels/blibli/connect", headers=h)
    assert res.json() == {"mode": "credentials", "authorize_url": None}
    keys = {
        "api_seller_key": "seller-key-123456",
        "business_partner_code": "TOQ-15130",
        "username": "owner@toko.id",
    }
    res = await client.post(f"{API}/channels/blibli/credentials", json=keys, headers=h)
    assert res.status_code == 200, res.text
    assert next(c for c in res.json() if c["platform"] == "blibli")["status"] == "connected"
    logged = [(a.after, a.details) for a in (await session.exec(select(AdminActivity))).all()]
    assert "seller-key-123456" not in repr(logged)

    # Disconnecting forgets the tokens.
    await client.post(f"{API}/channels/shopee/disconnect", headers=h)
    await session.refresh(conn)
    assert conn.status == "not_connected" and conn.secrets_enc is None
    marketplaces._fakes.clear()  # pyright: ignore[reportPrivateUsage]


async def _stock(session: AsyncSession, v: ProductVariant) -> int:
    await session.refresh(v)
    return v.stock


@pytest.mark.db
async def test_orders_take_our_stock_and_balance_goes_out(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    _, (v, w) = await product(session, "Biskuit", [("BSK-1", 50_000, 10), ("BSK-2", 90_000, 1)])
    shopee, tokped = fakes["shopee"], fakes["tokopedia"]
    shopee.add_listing("SHP-1", 10, "Biskuit Ayam 200 g")
    tokped.add_listing("TKP-1", 10)
    for p in ("shopee", "tokopedia"):
        assert (await connect(client, h, p)).endswith(f"connected={p}")

    # First sync: the platform SKUs show up unmapped.
    res = await client.post(f"{API}/sync", headers=h)
    assert res.status_code == 200, res.text
    res = await client.get(f"{API}/listings", params={"mapped": False}, headers=h)
    assert {x["platform_sku"] for x in res.json()["items"]} == {"SHP-1", "TKP-1"}
    for p, sku in (("shopee", "SHP-1"), ("tokopedia", "TKP-1")):
        res = await client.put(
            f"{API}/listings/mapping",
            json={"platform": p, "platform_sku": sku, "variant_id": str(v.id)},
            headers=h,
        )
        assert res.status_code == 200, res.text
    # One variant, one SKU per platform.
    res = await client.put(
        f"{API}/listings/mapping",
        json={"platform": "shopee", "platform_sku": "SHP-9", "variant_id": str(v.id)},
        headers=h,
    )
    assert res.status_code == 409

    # A Shopee sale of 2: our stock 10 → 8 through a marketplace_sale movement; Tokopedia gets 8.
    shopee.add_order("2511190001", [("SHP-1", 2, 48_000)])
    res = (await client.post(f"{API}/sync", headers=h)).json()["platforms"]
    by = {r["platform"]: r for r in res}
    assert by["shopee"]["orders_imported"] == 1 and by["shopee"]["units_sold"] == 2
    assert await _stock(session, v) == 8
    move = (
        await session.exec(select(StockMovement).where(StockMovement.reason == "marketplace_sale"))
    ).one()
    assert move.delta == -2 and move.marketplace_order_id is not None
    assert "Shopee 2511190001" in move.note
    assert ("TKP-1", 8) in tokped.pushed
    assert ("SHP-1", 8) not in shopee.pushed  # Shopee already shows 8 itself

    # Syncing again changes nothing (idempotent).
    res = (await client.post(f"{API}/sync", headers=h)).json()["platforms"]
    assert all(r["units_sold"] == 0 and r["orders_imported"] == 0 for r in res)
    assert await _stock(session, v) == 8

    # The buyer cancels: stock comes back and goes out again.
    shopee.set_status("2511190001", "cancelled")
    await client.post(f"{API}/sync", headers=h)
    assert await _stock(session, v) == 10
    assert ("TKP-1", 10) in tokped.pushed

    # An order for an unmapped SKU waits; mapping it takes the stock. Oversold units are flagged.
    shopee.add_order("2511190002", [("SHP-2", 3, 85_000)])
    await client.post(f"{API}/sync", headers=h)
    assert await _stock(session, w) == 1
    res = await client.get(f"{API}/listings", params={"mapped": False}, headers=h)
    assert (
        next(x for x in res.json()["items"] if x["platform_sku"] == "SHP-2")["pending_units"] == 3
    )
    res = await client.put(
        f"{API}/listings/mapping",
        json={"platform": "shopee", "platform_sku": "SHP-2", "variant_id": str(w.id)},
        headers=h,
    )
    assert res.json()["platforms"][0] == {
        "platform": "shopee",
        "ok": True,
        "orders_imported": 0,
        "orders_updated": 0,
        "units_sold": 1,
        "units_returned": 0,
        "units_short": 2,
        "stock_pushed": 0,
        "error": None,
    }
    assert await _stock(session, w) == 0
    stock = (await client.get(f"{API}/stock", params={"q": "BSK-2"}, headers=h)).json()
    assert stock["items"][0]["oversold_units"] == 2

    # Orders list and mismatch flag: Tokopedia's listing drifts until the next push.
    orders = (await client.get(f"{API}/orders", params={"platform": "shopee"}, headers=h)).json()
    assert orders["total"] == 2
    tokped.add_listing("TKP-1", 3)
    await client.post(f"{API}/sync", headers=h)  # pulls 3, then pushes 10 back
    assert ("TKP-1", 10) in tokped.pushed[-1:]
    rows = (await client.get(f"{API}/stock", params={"mismatch": True}, headers=h)).json()
    assert [r["sku"] for r in rows["items"]] == ["BSK-2"]  # only the oversold one


@pytest.mark.db
async def test_sync_maps_skus_that_equal_ours(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    _, (a, b, z, taken) = await product(
        session,
        "Snack",
        [("SNK-A", 20_000, 7), ("SNK-B", 20_000, 4), ("SNK-Z", 20_000, 0), ("SNK-T", 20_000, 5)],
    )
    shopee = fakes["shopee"]
    shopee.add_listing(" SNK-A ", 3)  # equal once trimmed: mapped, ours (7) goes out
    shopee.add_listing("SNK-Z", 9)  # ours is 0 while Shopee sells 9: left for a person
    shopee.add_listing("snk-b", 4)  # case differs: not the same SKU
    shopee.add_listing("OTHER-1", 2)  # SNK-T is already linked to it by hand
    shopee.add_listing("SNK-T", 2)
    await connect(client, h, "shopee")
    res = await client.put(
        f"{API}/listings/mapping",
        json={"platform": "shopee", "platform_sku": "OTHER-1", "variant_id": str(taken.id)},
        headers=h,
    )
    assert res.status_code == 200, res.text
    # A sale that arrived before the SKU was mapped takes stock as soon as it is.
    shopee.add_order("2512180001", [("SNK-B", 1, 20_000)])
    await client.post(f"{API}/sync", headers=h)

    res = await client.get(f"{API}/listings", headers=h)
    mapped = {x["platform_sku"]: x["sku"] for x in res.json()["items"]}
    assert mapped[" SNK-A "] == "SNK-A"
    assert mapped["SNK-B"] == "SNK-B"  # remembered from the order, then matched
    assert mapped["SNK-Z"] is None and mapped["snk-b"] is None and mapped["SNK-T"] is None
    assert mapped["OTHER-1"] == "SNK-T"
    assert await _stock(session, b) == 3
    assert (" SNK-A ", 7) in shopee.pushed
    assert not any(sku == "SNK-Z" for sku, _ in shopee.pushed)
    assert await _stock(session, a) == 7 and await _stock(session, z) == 0


@pytest.mark.db
async def test_failing_platform_doesnt_stop_the_others(
    client: httpx.AsyncClient,
    session: AsyncSession,
    fakes: dict[str, FakeMarketplaceChannel],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    _, (v,) = await product(session, "Snack", [("SN-1", 10_000, 5)])
    for p in ("shopee", "lazada"):
        await connect(client, h, p)
    for p, sku in (("shopee", "S1"), ("lazada", "L1")):
        fakes[p].add_listing(sku, 5)
        await client.put(
            f"{API}/listings/mapping",
            json={"platform": p, "platform_sku": sku, "variant_id": str(v.id)},
            headers=h,
        )
    fakes["lazada"].add_order("LZ-1", [("L1", 1, 10_000)])
    fakes["shopee"].fail = "timeout"
    # Through the jobs endpoint, as Render's outside scheduler calls it.
    monkeypatch.setattr(get_settings(), "jobs_secret", "rahasia-job")
    res = await client.post(
        "/api/v1/jobs/marketplace-sync",
        headers={"Authorization": "Bearer rahasia-job", "Origin": ""},
    )
    assert res.status_code == 200, res.text
    by = {r["platform"]: r for r in res.json()["platforms"]}
    assert by["shopee"]["ok"] is False and by["lazada"]["units_sold"] == 1
    assert await _stock(session, v) == 4
    shopee = next(
        c
        for c in (await client.get(f"{API}/channels", headers=h)).json()
        if c["platform"] == "shopee"
    )
    assert shopee["last_error"] and shopee["status"] == "connected"


@pytest.mark.db
async def test_reorder_dates_reminders_and_daily_sales(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    _, (v, _idle) = await product(session, "Kibble", [("KB-1", 100_000, 60), ("KB-2", 100_000, 9)])
    await connect(client, h, "shopee")
    fakes["shopee"].add_listing("S-KB1", 60)
    await client.put(
        f"{API}/listings/mapping",
        json={"platform": "shopee", "platform_sku": "S-KB1", "variant_id": str(v.id)},
        headers=h,
    )
    # 26 sold on Shopee and 2 in our shop over the last 28 days = 1 a day.
    now = datetime.now(UTC)
    for i in range(13):
        fakes["shopee"].add_order(f"SO-{i}", [("S-KB1", 2, 95_000)], at=now - timedelta(days=i))
    await client.post(f"{API}/sync", headers=h)
    buyer = await customer(session)
    await pay(session, await place_order(session, buyer, [(v, 2)]))
    assert await _stock(session, v) == 60 - 26 - 2

    res = await client.patch(
        f"{API}/stock/{v.id}", json={"reorder_point": 12, "lead_time_days": 7}, headers=h
    )
    assert res.status_code == 200
    rows = (await client.get(f"{API}/stock", headers=h)).json()["items"]
    row = next(r for r in rows if r["sku"] == "KB-1")
    today = (datetime.now(UTC) + timedelta(hours=7)).date()
    assert (row["sold_shop"], row["sold_marketplaces"], row["avg_daily_sales"]) == (2, 26, 1.0)
    assert row["stock_min_date"] == str(today + timedelta(days=32 - 12))
    assert row["reorder_date"] == str(today + timedelta(days=20 - 7))
    assert row["reorder_due"] is False  # 13 days away, reminders 7 days ahead
    assert next(r for r in rows if r["sku"] == "KB-2")["reorder_date"] is None  # no sales

    res = await client.put(
        f"{API}/settings", json={"sales_window_days": 28, "reminder_days": 14}, headers=h
    )
    assert res.status_code == 200
    due = (await client.get(f"{API}/stock", params={"reorder_due": True}, headers=h)).json()
    assert [r["sku"] for r in due["items"]] == ["KB-1"]
    dash = (await client.get("/api/v1/admin/dashboard", headers=h)).json()
    assert dash["reorder_due"] == 1 and dash["reorder_reminders"][0]["sku"] == "KB-1"

    daily = (await client.get(f"{API}/sales/daily", headers=h)).json()
    today_rows = {r["channel"]: r for r in daily["rows"] if r["day"] == str(today)}
    assert today_rows["shopee"]["quantity"] == 2 and today_rows["shopee"]["revenue"] == 190_000
    assert today_rows["shop"]["orders"] == 1 and today_rows["shop"]["quantity"] == 2


@pytest.mark.db
async def test_retention_removes_old_marketplace_orders(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    await product(session, "Treat", [("TR-1", 1_000, 5)])
    await connect(client, h, "shopee")
    fakes["shopee"].add_order("OLD", [("X", 1, 1_000)])
    fakes["shopee"].add_order("NEW", [("X", 1, 1_000)])
    await client.post(f"{API}/sync", headers=h)
    old = (
        await session.exec(
            select(MarketplaceOrder).where(MarketplaceOrder.platform_order_id == "OLD")
        )
    ).one()
    old.ordered_at = old.updated_at = datetime.now(UTC) - timedelta(days=365 * 11)
    await session.commit()
    result = await retention.purge(session)
    assert result["removed"]["marketplace_orders"] == 1
    left = (await session.exec(select(MarketplaceOrder.platform_order_id))).all()
    assert list(left) == ["NEW"]


@pytest.mark.db
async def test_fake_order_button_only_with_the_fake(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    await connect(client, h, "shopee")
    body = {
        "platform": "shopee",
        "platform_order_id": "UJI-1",
        "platform_sku": "SHP-UJI",
        "quantity": 1,
        "unit_price": 10_000,
    }
    res = await client.post(f"{API}/dev/fake-order", json=body, headers=h)
    assert res.status_code == 200 and res.json()["platforms"][0]["orders_imported"] == 1
    get_settings().marketplace_channels = "none"
    assert (await client.post(f"{API}/dev/fake-order", json=body, headers=h)).status_code == 422


@pytest.mark.db
async def test_tokens_are_refreshed_before_and_after_expiry(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    await connect(client, h, "shopee")
    conn = (
        await session.exec(
            select(MarketplaceConnection).where(MarketplaceConnection.platform == "shopee")
        )
    ).one()
    # About to end: refreshed before the sync, and the new token is stored (encrypted).
    conn.access_expires_at = datetime.now(UTC) + timedelta(minutes=2)
    old = conn.secrets_enc
    await session.commit()
    res = (await client.post(f"{API}/sync", headers=h)).json()["platforms"][0]
    assert res["ok"] and fakes["shopee"].refreshes == 1
    await session.refresh(conn)
    assert conn.secrets_enc != old
    assert conn.access_expires_at and conn.access_expires_at > datetime.now(UTC) + timedelta(
        hours=3
    )

    # Refused mid-sync: refreshed once and retried.
    fakes["shopee"].reject_tokens = 1
    res = (await client.post(f"{API}/sync", headers=h)).json()["platforms"][0]
    assert res["ok"] and fakes["shopee"].refreshes == 2

    # Refused again after the refresh: marked expired for the SUPERADMIN to reconnect.
    fakes["shopee"].reject_tokens = 2
    res = (await client.post(f"{API}/sync", headers=h)).json()["platforms"][0]
    assert not res["ok"]
    await session.refresh(conn)
    assert conn.status == "expired"


@pytest.mark.db
async def test_draft_products_from_platform_listings(
    client: httpx.AsyncClient, session: AsyncSession, fakes: dict[str, FakeMarketplaceChannel]
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    await product(session, "Lama", [("EXIST-1", 10_000, 0)])
    shopee = fakes["shopee"]
    listings = {  # one item with two models, one plain item, a SKU that's ours, an odd SKU
        "MULTI-A": ChannelListing("MULTI-A", "500:1", "Snack Kucing", 8, 25_000),
        "MULTI-B": ChannelListing("MULTI-B", "500:2", "Snack Kucing", 3, 27_000),
        "SOLO": ChannelListing("SOLO", "600:0", "Pasir Wangi", 5, 90_000),
        "exist-1": ChannelListing("exist-1", "700:0", "Lama", 4, 10_000),
        "pk 1/kg": ChannelListing("pk 1/kg", "800:0", "Pakan", 2, None),
    }
    shopee._listings.update(listings)  # pyright: ignore[reportPrivateUsage]
    await connect(client, h, "shopee")
    # Shopee already took 2 for an order that came in before anything was mapped.
    shopee.add_order("2512190001", [("MULTI-A", 2, 25_000)])
    shopee._listings["MULTI-A"] = listings["MULTI-A"]  # pyright: ignore[reportPrivateUsage]
    await client.post(f"{API}/sync", headers=h)

    staffer = await staff(session, {"marketplace": ["list", "update"]})
    res = await client.post(
        f"{API}/listings/import-products", json={"platform": "shopee"}, headers=bearer(staffer)
    )
    assert res.status_code == 403  # making products needs products/create too

    res = await client.post(
        f"{API}/listings/import-products", json={"platform": "shopee"}, headers=h
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["products"], body["variants"]) == (3, 4)
    assert body["skipped"] == [
        {"platform_sku": "exist-1", "reason": "SKU EXIST-1 sudah ada di toko"}
    ]

    ours = ["MULTI-A", "MULTI-B", "SOLO", "PK-1-KG"]
    variants = {
        v.sku: v
        for v in (
            await session.exec(
                select(ProductVariant).where(
                    col(ProductVariant.sku).in_(["MULTI-A", "MULTI-B", "SOLO", "PK-1-KG"])
                )
            )
        ).all()
    }
    assert set(variants) == set(ours)
    assert variants["MULTI-A"].product_id == variants["MULTI-B"].product_id
    # Shopee's 8 is after the order; we end at 8 too, not 6.
    assert await _stock(session, variants["MULTI-A"]) == 8
    assert await _stock(session, variants["SOLO"]) == 5
    assert variants["MULTI-B"].price == 27_000 and variants["PK-1-KG"].price == 0
    assert variants["SOLO"].name == "Default" and variants["MULTI-A"].name == "MULTI-A"
    products = (
        await session.exec(
            select(Product).where(col(Product.id).in_([v.product_id for v in variants.values()]))
        )
    ).all()
    assert {p.name for p in products} == {"Snack Kucing", "Pasir Wangi", "Pakan"}
    assert not any(p.is_active for p in products)  # drafts never reach the shop

    res = await client.get(f"{API}/listings", params={"mapped": False}, headers=h)
    assert [x["platform_sku"] for x in res.json()["items"]] == ["exist-1"]
    # Nothing left to import a second time; the next sync pushes nothing new.
    again = await client.post(
        f"{API}/listings/import-products", json={"platform": "shopee"}, headers=h
    )
    assert again.json()["products"] == 0
    await client.post(f"{API}/sync", headers=h)
    assert not any(sku in {"MULTI-A", "SOLO"} for sku, _ in shopee.pushed)
