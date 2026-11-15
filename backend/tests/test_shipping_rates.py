"""Coverage areas, addresses and shipping tiers (R13, R16, D10)."""

from datetime import timedelta

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.integrations.shipping import RateQuote
from app.integrations.shipping.fake import FakeShippingProvider
from app.integrations.shipping.kiriminaja import parse_rates
from app.models.base import utcnow
from app.models.shipping import ShippingCache
from app.services.shipping import group_tiers, tier_of, weight_bucket
from tests.factories import NEW_ADDRESS, bearer, customer, fill_cart, product, set_origin


def q(group: str, cost: int = 10_000, courier: str = "jne", code: str = "X") -> RateQuote:
    return RateQuote(courier, code, f"{courier} {code}", group, cost, "1-2")


# ---------------------------------------------------------------- pure


def test_tier_mapping_from_config(monkeypatch: pytest.MonkeyPatch) -> None:
    assert tier_of(q("same_day")) == "sameday"
    assert tier_of(q("one_day")) == tier_of(q("next_day")) == "nextday"
    assert tier_of(q("regular")) == tier_of(q("economy")) == "regular"
    assert tier_of(q("cargo")) == "cargo"
    assert tier_of(q("instant_bike")) is None  # unknown groups are hidden
    settings = get_settings()
    monkeypatch.setattr(
        settings, "shipping_tier_overrides", {"jne:JTR23": "cargo", "jne:OKE": "hidden"}
    )
    assert tier_of(q("regular", code="JTR23")) == "cargo"
    assert tier_of(q("regular", code="OKE")) is None


def test_tiers_hide_empty_and_light_cargo() -> None:
    quotes = [
        q("regular", 12_000, "jne", "REG"),
        q("regular", 9_000, "sicepat", "REG"),
        q("cargo", 40_000),
    ]
    light = group_tiers(quotes, weight_grams=2_000, cargo_min_grams=10_000)
    assert [t.tier for t in light] == ["regular"]
    assert [s.cost for s in light[0].services] == [9_000, 12_000]  # cheapest first
    heavy = group_tiers(quotes, weight_grams=10_000, cargo_min_grams=10_000)
    assert [t.tier for t in heavy] == ["regular", "cargo"]
    assert group_tiers([q("regular", 0)], 1_000, 10_000) == []  # a free/zero quote is junk


def test_weight_bucket_rounds_up() -> None:
    assert weight_bucket(1) == 100 and weight_bucket(100) == 100 and weight_bucket(101) == 200


def test_parse_kiriminaja_prices() -> None:
    body = {
        "status": True,
        "results": [
            {
                "service": "jne",
                "service_name": "JNE Reguler",
                "service_type": "REG23",
                "cost": "12000",
                "etd": "2-3",
                "group": "regular",
            },
            {"service": "sicepat", "service_type": "GOKIL", "cost": 45000, "group": "cargo"},
            {"service": "broken"},
        ],
    }
    quotes = parse_rates(body)
    assert [(x.courier_code, x.service_code, x.cost, x.group) for x in quotes] == [
        ("jne", "REG23", 12_000, "regular"),
        ("sicepat", "GOKIL", 45_000, "cargo"),
    ]


# ---------------------------------------------------------------- API

pytestmark_db = pytest.mark.db


@pytestmark_db
async def test_area_cascade(client: httpx.AsyncClient, shipping: FakeShippingProvider) -> None:
    provinces = (await client.get("/api/v1/shipping/areas/provinces")).json()
    assert {"id": "6", "name": "DKI Jakarta", "postal_code": None} in provinces
    cities = (await client.get("/api/v1/shipping/areas/provinces/6/cities")).json()
    assert [c["name"] for c in cities] == ["Jakarta Selatan", "Jakarta Timur"]
    districts = (await client.get("/api/v1/shipping/areas/cities/152/districts")).json()
    assert [d["id"] for d in districts] == ["2096", "2097"]
    # Cached: the provider is asked once per list.
    await client.get("/api/v1/shipping/areas/provinces")
    assert shipping.calls.count("provinces") == 1
    assert (await client.get("/api/v1/shipping/areas/provinces/x/cities")).status_code == 422


@pytestmark_db
async def test_provider_down_is_a_503(
    client: httpx.AsyncClient, shipping: FakeShippingProvider
) -> None:
    shipping.down = True
    res = await client.get("/api/v1/shipping/areas/provinces")
    assert res.status_code == 503 and res.json()["error"]["code"] == "SHIPPING_UNAVAILABLE"


@pytestmark_db
async def test_addresses_crud_uses_provider_names(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await customer(session)
    h = bearer(user, "shop")
    tampered = {**NEW_ADDRESS, "district_id": "2110"}  # Cakung isn't in Jakarta Selatan
    res = await client.post("/api/v1/addresses", json=tampered, headers=h)
    assert res.status_code == 422
    res = await client.post("/api/v1/addresses", json={**NEW_ADDRESS, "phone": "0812"}, headers=h)
    assert res.status_code == 422

    first = (await client.post("/api/v1/addresses", json=NEW_ADDRESS, headers=h)).json()
    assert first["district"] == "Tebet" and first["city"] == "Jakarta Selatan"
    assert first["is_default"] is True  # the first one is the default
    second = (
        await client.post(
            "/api/v1/addresses",
            json={**NEW_ADDRESS, "city_id": "153", "district_id": "2110", "is_default": True},
            headers=h,
        )
    ).json()
    listed = (await client.get("/api/v1/addresses", headers=h)).json()
    assert [a["id"] for a in listed] == [second["id"], first["id"]]
    assert [a["is_default"] for a in listed] == [True, False]

    other = await customer(session, "lain@example.com")
    res = await client.delete(f"/api/v1/addresses/{first['id']}", headers=bearer(other, "shop"))
    assert res.status_code == 404
    assert (await client.delete(f"/api/v1/addresses/{second['id']}", headers=h)).status_code == 204
    [left] = (await client.get("/api/v1/addresses", headers=h)).json()
    assert left["id"] == first["id"] and left["is_default"] is True


@pytestmark_db
async def test_options_by_tier_and_cache(
    client: httpx.AsyncClient, session: AsyncSession, shipping: FakeShippingProvider
) -> None:
    user = await customer(session)
    h = bearer(user, "shop")
    _, [v] = await product(session, variants=[("SH-1", 10_000, 100)])
    await fill_cart(client, user, [(v, 2)])  # 500 g

    res = await client.get("/api/v1/checkout/shipping-options?district_id=2097", headers=h)
    assert res.status_code == 503 and res.json()["error"]["code"] == "SHIPPING_ORIGIN_MISSING"

    await set_origin(session)
    body = (
        await client.get("/api/v1/checkout/shipping-options?district_id=2097", headers=h)
    ).json()
    assert body["weight_grams"] == 500
    assert [t["tier"] for t in body["tiers"]] == [
        "sameday",
        "nextday",
        "regular",
    ]  # no cargo < 10 kg
    far = (await client.get("/api/v1/checkout/shipping-options?district_id=771", headers=h)).json()
    assert [t["tier"] for t in far["tiers"]] == ["nextday", "regular"]  # no same day across cities

    calls = len([c for c in shipping.calls if c.startswith("rates")])
    await client.get("/api/v1/checkout/shipping-options?district_id=2097", headers=h)
    assert len([c for c in shipping.calls if c.startswith("rates")]) == calls  # cached

    # A stale entry is fetched again.
    row = await session.get(ShippingCache, "rates:fake:2096:2097:500")
    assert row is not None
    row.expires_at = utcnow() - timedelta(minutes=1)
    session.add(row)
    await session.commit()
    await client.get("/api/v1/checkout/shipping-options?district_id=2097", headers=h)
    assert len([c for c in shipping.calls if c.startswith("rates")]) == calls + 1

    # 10 kg or more shows cargo (R16, threshold from store settings).
    await fill_cart(client, user, [(v, 38)])  # 40 x 250 g
    heavy = (
        await client.get("/api/v1/checkout/shipping-options?district_id=771", headers=h)
    ).json()
    assert heavy["tiers"][-1]["tier"] == "cargo"


async def test_kiriminaja_rate_limit_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    """The sandbox answers its 10-a-minute limit with a 302 to its home page."""
    from app.core.config import Settings
    from app.integrations.shipping import ShippingUnavailableError, kiriminaja

    real = httpx.AsyncClient

    def fake_client(**kwargs: object) -> httpx.AsyncClient:
        def handler(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(302, headers={"location": "https://tdev.kiriminaja.com"})

        return real(transport=httpx.MockTransport(handler), **kwargs)  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(kiriminaja.httpx, "AsyncClient", fake_client)
    ka = kiriminaja.KiriminAjaProvider(
        Settings(app_env="test", kiriminaja_api_key="k", kiriminaja_sandbox=True)  # pyright: ignore[reportCallIssue]
    )
    with pytest.raises(ShippingUnavailableError) as err:
        await ka.cities("6")
    assert "rate limited" in (err.value.details or {})["reason"]
