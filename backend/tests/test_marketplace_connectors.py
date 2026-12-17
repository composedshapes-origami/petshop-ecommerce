"""The real marketplace connectors against recorded responses (R24, D44). No network.

Each test checks what a platform will see from us (signature, parameters, body) and how we
read what it sends back. The responses follow each platform's published format; where that
format isn't verified (Blibli), the test pins today's assumption so a correction shows up.
"""

import base64
import hashlib
import hmac
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations.marketplaces import (
    ChannelTokens,
    MarketplaceTokenError,
    MarketplaceUnavailableError,
    StockTarget,
)
from app.integrations.marketplaces.blibli import BlibliChannel, signature, signature_date
from app.integrations.marketplaces.lazada import LazadaChannel
from app.integrations.marketplaces.shopee import ShopeeChannel
from app.integrations.marketplaces.tiktok import TikTokShopChannel

Route = Callable[[httpx.Request], dict[str, Any]] | dict[str, Any] | list[dict[str, Any]]


class Recorder:
    """A MockTransport that answers by path and keeps every request."""

    def __init__(self, routes: dict[str, Route]) -> None:
        self.routes = routes
        self.requests: list[httpx.Request] = []
        self.calls: dict[str, int] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        route = self.routes[path]
        n = self.calls.get(path, 0)
        self.calls[path] = n + 1
        if callable(route):
            body = route(request)
        elif isinstance(route, list):
            body = route[min(n, len(route) - 1)]
        else:
            body = route
        return httpx.Response(200, json=body)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self)

    def query(self, i: int = -1) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(self.requests[i].url.query.decode()).items()}


def settings(**kw: Any) -> Settings:
    return Settings(app_env="test", marketplace_sandbox=True, **kw)  # pyright: ignore[reportCallIssue]


def tokens(secrets: dict[str, str], **extra: str) -> ChannelTokens:
    return ChannelTokens(
        secrets=secrets, shop_id=extra.get("shop_id", ""), shop_name="", extra=extra
    )


SINCE = datetime(2026, 11, 20, tzinfo=UTC)

# ---------------------------------------------------------------- Shopee


def shopee(rec: Recorder, connected: bool = True) -> ShopeeChannel:
    s = settings(shopee_partner_id="1001", shopee_partner_key="pkey")
    t = tokens({"access_token": "AT", "refresh_token": "RT"}, shop_id="555") if connected else None
    return ShopeeChannel(s, t, rec.transport())


def shopee_sign(base: str) -> str:
    return hmac.new(b"pkey", base.encode(), hashlib.sha256).hexdigest()


async def test_shopee_signs_and_connects() -> None:
    rec = Recorder(
        {
            "/api/v2/auth/token/get": {
                "access_token": "AT",
                "refresh_token": "RT",
                "expire_in": 14400,
                "error": "",
            },
            "/api/v2/shop/get_shop_info": {"shop_name": "Petshop Official", "error": ""},
        }
    )
    ch = shopee(rec, connected=False)
    url = urlsplit(ch.authorize_url("st4te", "https://toko.id/api/v1/marketplace/callback"))
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert url.netloc == "openplatform.sandbox.test-stable.shopee.sg"
    assert q["sign"] == shopee_sign(f"1001/api/v2/shop/auth_partner{q['timestamp']}")
    assert q["redirect"] == "https://toko.id/api/v1/marketplace/callback?state=st4te"

    t = await ch.exchange({"code": "C0DE", "shop_id": "555", "state": "st4te"}, "x")
    assert json.loads(rec.requests[0].content) == {
        "code": "C0DE",
        "shop_id": 555,
        "partner_id": 1001,
    }
    q = rec.query(0)
    assert q["sign"] == shopee_sign(f"1001/api/v2/auth/token/get{q['timestamp']}")
    # Shop calls add the token and shop id to the signed string.
    q = rec.query(1)
    assert q["sign"] == shopee_sign(f"1001/api/v2/shop/get_shop_info{q['timestamp']}AT555")
    assert (t.shop_id, t.shop_name, t.secrets["refresh_token"]) == ("555", "Petshop Official", "RT")
    assert t.access_expires_at and t.access_expires_at > datetime.now(UTC) + timedelta(hours=3)


async def test_shopee_orders_listings_and_stock() -> None:
    item = {
        "item_id": 11,
        "model_id": 22,
        "item_sku": "BSK",
        "model_sku": "BSK-200",
        "model_quantity_purchased": 2,
        "model_discounted_price": 68000,
        "item_name": "Biskuit",
    }
    rec = Recorder(
        {
            "/api/v2/order/get_order_list": [
                {
                    "error": "",
                    "response": {
                        "more": True,
                        "next_cursor": "c2",
                        "order_list": [{"order_sn": "A1"}],
                    },
                },
                {"error": "", "response": {"more": False, "order_list": [{"order_sn": "A2"}]}},
            ],
            "/api/v2/order/get_order_detail": {
                "error": "",
                "response": {
                    "order_list": [
                        {
                            "order_sn": "A1",
                            "order_status": "READY_TO_SHIP",
                            "create_time": 1795000000,
                            "update_time": 1795000100,
                            "total_amount": 136000,
                            "item_list": [item],
                        },
                        {
                            "order_sn": "A2",
                            "order_status": "CANCELLED",
                            "create_time": 1795000000,
                            "item_list": [],
                        },
                    ]
                },
            },
            "/api/v2/product/get_item_list": {
                "error": "",
                "response": {"item": [{"item_id": 11}, {"item_id": 12}], "has_next_page": False},
            },
            "/api/v2/product/get_item_base_info": {
                "error": "",
                "response": {
                    "item_list": [
                        {"item_id": 11, "item_name": "Biskuit", "has_model": True},
                        {
                            "item_id": 12,
                            "item_name": "Mainan",
                            "item_sku": "MN-1",
                            "has_model": False,
                            "stock_info_v2": {"seller_stock": [{"stock": 7}]},
                            "price_info": [{"current_price": 30000}],
                        },
                    ]
                },
            },
            "/api/v2/product/get_model_list": {
                "error": "",
                "response": {
                    "model": [
                        {
                            "model_id": 22,
                            "model_sku": "BSK-200",
                            "stock_info_v2": {"summary_info": {"total_available_stock": 9}},
                        }
                    ]
                },
            },
            "/api/v2/product/update_stock": {"error": "", "response": {"failure_list": []}},
        }
    )
    ch = shopee(rec)
    orders = await ch.orders(datetime.now(UTC) - timedelta(days=1))
    assert rec.query(1)["cursor"] == "c2"  # second page
    assert rec.query(2)["order_sn_list"] == "A1,A2"
    first = orders[0]
    assert (first.status, first.total) == ("paid", 136000)
    assert first.ordered_at == datetime.fromtimestamp(1795000000, UTC)
    assert [
        (x.platform_sku, x.quantity, x.unit_price, x.platform_item_id) for x in first.lines
    ] == [("BSK-200", 2, 68000, "11:22")]
    assert orders[1].status == "cancelled"

    listings = await ch.listings()
    assert [(x.platform_sku, x.platform_item_id, x.stock, x.price) for x in listings] == [
        ("BSK-200", "11:22", 9, None),
        ("MN-1", "12:0", 7, 30000),
    ]
    await ch.push_stock(StockTarget("BSK-200", "11:22", 58, 9))
    assert json.loads(rec.requests[-1].content) == {
        "item_id": 11,
        "stock_list": [{"model_id": 22, "seller_stock": [{"stock": 58}]}],
    }


async def test_shopee_errors() -> None:
    rec = Recorder(
        {"/api/v2/shop/get_shop_info": {"error": "error_auth", "message": "Invalid access_token."}}
    )
    with pytest.raises(MarketplaceTokenError):
        await shopee(rec).shop_call("GET", "/api/v2/shop/get_shop_info")

    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    ch = ShopeeChannel(
        settings(shopee_partner_id="1", shopee_partner_key="k"),
        tokens({"access_token": "A"}, shop_id="1"),
        httpx.MockTransport(boom),
    )
    with pytest.raises(MarketplaceUnavailableError):
        await ch.listings()


# ---------------------------------------------------------------- Lazada


def lazada(rec: Recorder) -> LazadaChannel:
    s = settings(lazada_app_key="100", lazada_app_secret="lsecret")
    return LazadaChannel(s, tokens({"access_token": "LT", "refresh_token": "LR"}), rec.transport())


async def test_lazada_signing_orders_and_stock() -> None:
    unit = {"sku": "KB-1", "sku_id": 5, "product_id": 4, "paid_price": "50000.00"}
    rec = Recorder(
        {
            "/rest/orders/get": {
                "code": "0",
                "data": {
                    "countTotal": 1,
                    "orders": [
                        {
                            "order_id": 9001,
                            "created_at": "2026-11-24 10:00:00 +0700",
                            "updated_at": "2026-11-24 10:05:00 +0700",
                            "statuses": ["pending"],
                            "price": "100,000.00",
                        }
                    ],
                },
            },
            "/rest/orders/items/get": {
                "code": "0",
                "data": [
                    {
                        "order_id": 9001,
                        "order_items": [
                            {**unit, "status": "pending"},
                            {**unit, "status": "pending"},
                        ],
                    }
                ],
            },
            "/rest/product/stock/sellable/update": {"code": "0"},
        }
    )
    ch = lazada(rec)
    orders = await ch.orders(SINCE)
    q = rec.query(0)
    signed = {k: v for k, v in q.items() if k != "sign"}
    text = "/orders/get" + "".join(f"{k}{signed[k]}" for k in sorted(signed))
    assert q["sign"] == hmac.new(b"lsecret", text.encode(), hashlib.sha256).hexdigest().upper()
    assert q["access_token"] == "LT" and q["sign_method"] == "sha256"
    assert q["update_after"] == "2026-11-20T00:00:00+00:00"
    assert json.loads(rec.query(1)["order_ids"]) == [9001]
    o = orders[0]
    # One Lazada item per unit: two rows of KB-1 are one line of 2.
    assert (o.status, o.total) == ("paid", 100000)
    assert [(x.platform_sku, x.quantity, x.unit_price) for x in o.lines] == [("KB-1", 2, 50000)]
    assert o.ordered_at == datetime(2026, 11, 24, 3, 0, tzinfo=UTC)

    await ch.push_stock(StockTarget("KB-1", "4:5", 12, 9))
    form = parse_qs(rec.requests[-1].content.decode())
    assert "<SellableQuantity>12</SellableQuantity>" in form["payload"][0]
    assert "<ItemId>4</ItemId><SkuId>5</SkuId>" in form["payload"][0]

    rec.routes["/rest/orders/get"] = {"code": "IllegalAccessToken", "message": "expired"}
    with pytest.raises(MarketplaceTokenError):
        await ch.orders(SINCE)


async def test_lazada_connects_with_the_indonesian_seller() -> None:
    rec = Recorder(
        {
            "/rest/auth/token/create": {
                "code": "0",
                "access_token": "LT",
                "refresh_token": "LR",
                "expires_in": 604800,
                "refresh_expires_in": 2592000,
                "account": "owner@toko.id",
                "country_user_info": [
                    {"country": "my", "seller_id": "1"},
                    {"country": "id", "seller_id": "77"},
                ],
            },
            "/rest/seller/get": {"code": "0", "data": {"name": "Petshop ID"}},
        }
    )
    ch = LazadaChannel(settings(lazada_app_key="100", lazada_app_secret="s"), None, rec.transport())
    url = urlsplit(ch.authorize_url("st", "https://toko.id/api/v1/marketplace/callback"))
    assert url.netloc == "auth.lazada.com" and parse_qs(url.query)["state"] == ["st"]
    t = await ch.exchange({"code": "C"}, "x")
    assert (t.shop_id, t.shop_name) == ("77", "Petshop ID")
    assert rec.requests[0].url.host == "auth.lazada.com"


# ---------------------------------------------------------------- TikTok Shop / Tokopedia


def tiktok(rec: Recorder) -> TikTokShopChannel:
    s = settings(tiktok_shop_app_key="ak", tiktok_shop_app_secret="sec")
    t = tokens({"access_token": "TT", "refresh_token": "TR"}, shop_cipher="CIPH", shop_code="ID1")
    return TikTokShopChannel(s, t, rec.transport())


async def test_tiktok_signs_with_the_body_and_maps_orders() -> None:
    unit = {"seller_sku": "KB-1", "sku_id": "s1", "product_id": "p1", "sale_price": "48000"}
    rec = Recorder(
        {
            "/order/202309/orders/search": [
                {
                    "code": 0,
                    "data": {
                        "next_page_token": "p2",
                        "orders": [
                            {
                                "id": "5760001",
                                "status": "AWAITING_SHIPMENT",
                                "create_time": 1795000000,
                                "update_time": 1795000500,
                                "payment": {"total_amount": "96000"},
                                "line_items": [unit, unit],
                            }
                        ],
                    },
                },
                {
                    "code": 0,
                    "data": {
                        "orders": [
                            {"id": "5760002", "status": "CANCELLED", "create_time": 1795000000}
                        ]
                    },
                },
            ],
            "/product/202309/products/p1/inventory/update": {"code": 0, "data": {}},
        }
    )
    ch = tiktok(rec)
    orders = await ch.orders(SINCE)
    req = rec.requests[0]
    q = rec.query(0)
    assert req.headers["x-tts-access-token"] == "TT" and "access_token" not in q
    assert q["shop_cipher"] == "CIPH" and rec.query(1)["page_token"] == "p2"
    signed = {k: v for k, v in q.items() if k != "sign"}
    text = (
        "/order/202309/orders/search"
        + "".join(f"{k}{signed[k]}" for k in sorted(signed))
        + req.content.decode()
    )
    assert q["sign"] == hmac.new(b"sec", f"sec{text}sec".encode(), hashlib.sha256).hexdigest()
    assert json.loads(req.content)["update_time_ge"] == int(SINCE.timestamp())
    assert [(o.status, o.total) for o in orders] == [("paid", 96000), ("cancelled", 0)]
    assert [(x.platform_sku, x.quantity, x.unit_price) for x in orders[0].lines] == [
        ("KB-1", 2, 48000)
    ]

    await ch.push_stock(StockTarget("KB-1", "p1:s1:wh9", 40, 38))
    assert json.loads(rec.requests[-1].content) == {
        "skus": [{"id": "s1", "inventory": [{"quantity": 40, "warehouse_id": "wh9"}]}]
    }

    rec.routes["/order/202309/orders/search"] = {"code": 105002, "message": "Expired credentials"}
    with pytest.raises(MarketplaceTokenError):
        await ch.orders(SINCE)


async def test_tiktok_exchange_picks_the_right_shop() -> None:
    token = {
        "code": 0,
        "data": {
            "access_token": "TT",
            "refresh_token": "TR",
            "access_token_expire_in": 1795600000,
            "refresh_token_expire_in": 1800000000,
        },
    }
    shops = {
        "code": 0,
        "data": {
            "shops": [
                {"id": "1", "name": "Petshop TikTok", "cipher": "C1", "code": "IDTT"},
                {"id": "2", "name": "Petshop Tokopedia", "cipher": "C2", "code": "IDTP"},
            ]
        },
    }
    rec = Recorder({"/api/v2/token/get": token, "/authorization/202309/shops": shops})
    s = settings(tiktok_shop_app_key="ak", tiktok_shop_app_secret="sec")
    ch = TikTokShopChannel(s, None, rec.transport(), platform="tokopedia")
    # Two shops and no code set: refused with the choices, nothing stored.
    with pytest.raises(AppError) as err:
        await ch.exchange({"code": "C"}, "x")
    assert err.value.code == "MARKETPLACE_SHOP_AMBIGUOUS"
    assert err.value.details and err.value.details["setting"] == "TOKOPEDIA_SHOP_CODE"

    s = settings(tiktok_shop_app_key="ak", tiktok_shop_app_secret="sec", tokopedia_shop_code="IDTP")
    ch = TikTokShopChannel(s, None, rec.transport(), platform="tokopedia")
    t = await ch.exchange({"code": "C"}, "x")
    assert (t.shop_id, t.shop_name, t.extra["shop_cipher"]) == ("2", "Petshop Tokopedia", "C2")
    assert t.access_expires_at == datetime.fromtimestamp(1795600000, UTC)  # absolute time
    assert rec.requests[0].url.host == "auth.tiktok-shops.com"
    assert "shop_cipher" not in rec.query(1)  # the shop list is account-wide


# ---------------------------------------------------------------- Blibli (format unverified)


def blibli(rec: Recorder, signature_key: str = "") -> BlibliChannel:
    s = settings(blibli_client_id="cid", blibli_client_key="ckey")
    secrets = {"api_seller_key": "SELLER"}
    if signature_key:
        secrets["signature_key"] = signature_key
    t = tokens(secrets, business_partner_code="TOQ-1", username="owner@toko.id")
    return BlibliChannel(s, t, rec.transport())


def test_blibli_signature_matches_the_official_client() -> None:
    ms = 1796083200000  # 2026-12-01 07:00 WIB
    assert signature_date(ms) == "Tue Dec 01 07:00:00 WIB 2026"
    body = b'{"a":1}'
    expected_text = (
        "POST\n"
        + hashlib.md5(body).hexdigest()  # noqa: S324
        + "\napplication/json\nTue Dec 01 07:00:00 WIB 2026\n/mtaapi/api/x"
    )
    mac = hmac.new(b"sig", expected_text.encode(), hashlib.sha256).digest()
    assert signature("sig", "POST", "/mta/api/x", body, ms) == base64.b64encode(mac).decode()


async def test_blibli_headers_orders_and_stock_difference() -> None:
    row = {"orderDate": 1795000000000, "merchantSku": "KB-1", "gdnSku": "G-1"}
    rec = Recorder(
        {
            "/v2/proxy/mta/api/businesspartner/v1/order/orderList": {
                "success": True,
                "content": [
                    {
                        **row,
                        "orderNo": "B1",
                        "orderStatus": "FP",
                        "qty": 2,
                        "finalPrice": 50000,
                        "totalPrice": 100000,
                    },
                    {**row, "orderNo": "B2", "orderStatus": "X", "qty": 1},
                ],
                "pageMetaData": {"totalRecords": 2},
            },
            "/v2/proxy/mta/api/businesspartner/v1/product/updateProductSummary": {"success": True},
        }
    )
    ch = blibli(rec, signature_key="sig")
    orders = await ch.orders(SINCE)
    req = rec.requests[0]
    assert req.headers["Authorization"] == "Basic " + base64.b64encode(b"cid:ckey").decode()
    assert req.headers["Api-Seller-Key"] == "SELLER" and req.headers["Signature"]
    q = rec.query(0)
    assert (q["storeId"], q["businessPartnerCode"], q["username"]) == (
        "10001",
        "TOQ-1",
        "owner@toko.id",
    )
    assert q["filterStartDate"] == "2026-11-20 07:00:00"  # WIB
    assert [(o.platform_order_id, o.status, o.total) for o in orders] == [
        ("B1", "paid", 100000),
        ("B2", "cancelled", 0),
    ]
    assert [(x.platform_sku, x.quantity) for x in orders[0].lines] == [("KB-1", 2)]

    await ch.push_stock(StockTarget("KB-1", "G-1", 58, 60))
    assert json.loads(rec.requests[-1].content) == {
        "merchantCode": "TOQ-1",
        "productRequests": [{"gdnSku": "G-1", "stock": -2}],
    }
    calls = len(rec.requests)
    await ch.push_stock(StockTarget("KB-1", "G-1", 60, 60))  # no difference, no call
    assert len(rec.requests) == calls
