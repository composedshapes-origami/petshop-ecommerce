"""Lazada Open Platform, Indonesia (R24, D44).

Signing: every parameter except `sign` (the API's own plus `app_key`, `timestamp` in ms,
`sign_method=sha256` and `access_token`) sorted by name, each as `key + value`, prefixed with
the API path, HMAC-SHA256 with the app secret, UPPERCASE hex. POST parameters are signed the
same way and sent as a form body.

Lazada returns one order item per unit, so lines are counted per SKU.
"""

import hashlib
import hmac
import json
import time
from collections import Counter
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from urllib.parse import urlencode
from xml.sax.saxutils import escape

import httpx

from app.core.config import Settings
from app.integrations.marketplaces import (
    ChannelListing,
    ChannelOrder,
    ChannelOrderLine,
    ChannelOrderStatus,
    ChannelTokens,
    ConnectMode,
    MarketplaceApiError,
    MarketplaceTokenError,
    StockTarget,
)
from app.integrations.marketplaces.base import HttpChannel, expiry, iso, obj, rows, rupiah

API = "https://api.lazada.co.id/rest"
AUTH = "https://auth.lazada.com"
PAGE = 100

TOKEN_CODES = {"IllegalAccessToken", "AccessTokenExpired", "MissingAccessToken", "InvalidToken"}
# Item statuses, most decisive first (an order's items can differ).
RANK: list[tuple[str, ChannelOrderStatus]] = [
    ("returned", "returned"),
    ("shipped_back", "returned"),
    ("shipped_back_success", "returned"),
    ("failed", "returned"),
    ("delivered", "completed"),
    ("confirmed", "completed"),
    ("shipped", "shipped"),
    ("ready_to_ship", "paid"),
    ("packed", "paid"),
    ("repacked", "paid"),
    ("pending", "paid"),
    ("topack", "paid"),
    ("unpaid", "unpaid"),
]


class LazadaChannel(HttpChannel):
    platform = "lazada"
    connect_mode: ConnectMode = "oauth"

    def __init__(
        self,
        settings: Settings,
        tokens: ChannelTokens | None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(tokens, transport)
        self.app_key = settings.lazada_app_key or ""
        self.app_secret = (settings.lazada_app_secret or "").encode()

    def sign(self, path: str, params: Mapping[str, Any]) -> str:
        text = path + "".join(f"{k}{params[k]}" for k in sorted(params))
        return hmac.new(self.app_secret, text.encode(), hashlib.sha256).hexdigest().upper()

    async def call(
        self,
        path: str,
        params: Mapping[str, Any] | None = None,
        *,
        method: str = "GET",
        base: str = API,
        token: bool = True,
    ) -> dict[str, Any]:
        system: dict[str, Any] = {
            "app_key": self.app_key,
            "timestamp": str(int(time.time() * 1000)),
            "sign_method": "sha256",
        }
        if token:
            system["access_token"] = self.secret("access_token")
        api = {k: str(v) for k, v in (params or {}).items()}
        system["sign"] = self.sign(path, {**system, **api})
        if method == "GET":
            body = await self.send("GET", base + path, params={**system, **api})
        else:
            body = await self.send("POST", base + path, params=system, data=api)
        result = obj(body)
        code = str(result.get("code", "0"))
        if code != "0":
            message = str(result.get("message") or code)
            if code in TOKEN_CODES:
                raise MarketplaceTokenError(self.platform, message)
            raise MarketplaceApiError(self.platform, code, message)
        return result

    # ---------------------------------------------------------------- connecting

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        query = {
            "response_type": "code",
            "force_auth": "true",
            "redirect_uri": redirect_uri,
            "client_id": self.app_key,
            "state": state,
        }
        return f"{AUTH}/oauth/authorize?{urlencode(query)}"

    def _tokens(self, result: dict[str, Any]) -> ChannelTokens:
        now = datetime.now(UTC)
        sellers = rows(result.get("country_user_info")) or [{}]
        seller = next((s for s in sellers if str(s.get("country", "")).lower() == "id"), sellers[0])
        tokens = ChannelTokens(
            secrets={
                "access_token": str(result["access_token"]),
                "refresh_token": str(result["refresh_token"]),
            },
            shop_id=str(seller.get("seller_id") or result.get("account") or ""),
            shop_name=self.tokens.shop_name if self.tokens else str(result.get("account") or ""),
            access_expires_at=expiry(result.get("expires_in"), now),
            refresh_expires_at=expiry(result.get("refresh_expires_in"), now),
        )
        self.tokens = tokens
        return tokens

    async def exchange(self, params: Mapping[str, str], redirect_uri: str) -> ChannelTokens:
        if not params.get("code"):
            raise MarketplaceApiError(self.platform, "callback", "code tidak ada")
        result = await self.call(
            "/auth/token/create",
            {"code": params["code"]},
            method="POST",
            base=AUTH + "/rest",
            token=False,
        )
        tokens = self._tokens(result)
        seller = obj((await self.call("/seller/get")).get("data"))
        tokens.shop_name = str(seller.get("name") or tokens.shop_name or "Lazada")
        return tokens

    async def refresh(self) -> ChannelTokens:
        result = await self.call(
            "/auth/token/refresh",
            {"refresh_token": self.secret("refresh_token")},
            method="POST",
            base=AUTH + "/rest",
            token=False,
        )
        return self._tokens(result)

    # ---------------------------------------------------------------- orders

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        heads: list[dict[str, Any]] = []
        offset = 0
        while True:
            result = await self.call(
                "/orders/get",
                {
                    "update_after": since.astimezone(UTC).isoformat(timespec="seconds"),
                    "sort_by": "updated_at",
                    "sort_direction": "ASC",
                    "offset": offset,
                    "limit": PAGE,
                },
            )
            data = obj(result.get("data"))
            page = rows(data.get("orders"))
            heads += page
            offset += len(page)
            if not page or offset >= int(data.get("countTotal") or data.get("count") or 0):
                break
        out: list[ChannelOrder] = []
        for i in range(0, len(heads), 50):
            batch = heads[i : i + 50]
            ids = json.dumps([int(h["order_id"]) for h in batch])
            result = await self.call("/orders/items/get", {"order_ids": ids})
            items = rows(result.get("data"))
            by_order = {str(x.get("order_id")): rows(x.get("order_items")) for x in items}
            out += [_parse_order(h, by_order.get(str(h["order_id"]), [])) for h in batch]
        return out

    # ---------------------------------------------------------------- listings and stock

    async def listings(self) -> list[ChannelListing]:
        out: list[ChannelListing] = []
        offset = 0
        while True:
            result = await self.call(
                "/products/get", {"filter": "live", "offset": offset, "limit": 50}
            )
            data = obj(result.get("data"))
            products = rows(data.get("products"))
            for p in products:
                name = str(obj(p.get("attributes")).get("name") or "")
                for s in rows(p.get("skus")):
                    out.append(
                        ChannelListing(
                            platform_sku=str(s.get("SellerSku") or s.get("SkuId")),
                            platform_item_id=f"{p.get('item_id')}:{s.get('SkuId')}",
                            name=name,
                            stock=int(s.get("sellableStock", s.get("quantity")) or 0),
                            price=rupiah(s.get("special_price") or s.get("price")) or None,
                        )
                    )
            offset += len(products)
            if not products or offset >= int(data.get("total_products") or 0):
                break
        return out

    async def push_stock(self, target: StockTarget) -> None:
        item_id, _, sku_id = (target.platform_item_id or "").partition(":")
        payload = (
            "<Request><Product><Skus><Sku>"
            f"<ItemId>{escape(item_id)}</ItemId><SkuId>{escape(sku_id)}</SkuId>"
            f"<SellerSku>{escape(target.platform_sku)}</SellerSku>"
            f"<SellableQuantity>{max(target.quantity, 0)}</SellableQuantity>"
            "</Sku></Skus></Product></Request>"
        )
        await self.call("/product/stock/sellable/update", {"payload": payload}, method="POST")


# ---------------------------------------------------------------- response mapping


def _status(statuses: list[str]) -> ChannelOrderStatus:
    names = {s.lower() for s in statuses}
    if names and names <= {"canceled", "cancelled"}:
        return "cancelled"
    for name, ours in RANK:
        if name in names:
            return ours
    return "paid"


def _sku(item: dict[str, Any]) -> str:
    return str(item.get("sku") or item.get("shop_sku"))


def _parse_order(head: dict[str, Any], items: list[dict[str, Any]]) -> ChannelOrder:
    live = [i for i in items if str(i.get("status", "")).lower() not in ("canceled", "cancelled")]
    use = live or items
    counts = Counter(_sku(i) for i in use)
    first = {_sku(i): i for i in use}
    lines = [
        ChannelOrderLine(
            platform_sku=sku,
            quantity=qty,
            unit_price=rupiah(first[sku].get("paid_price") or first[sku].get("item_price")),
            platform_item_id=f"{first[sku].get('product_id', '')}:{first[sku].get('sku_id', '')}",
            name=str(first[sku].get("name") or ""),
        )
        for sku, qty in counts.items()
    ]
    head_statuses: Any = head.get("statuses")
    statuses = (
        [str(x) for x in cast(list[object], head_statuses)]
        if isinstance(head_statuses, list)
        else [str(i.get("status", "")) for i in items]
    )
    return ChannelOrder(
        platform_order_id=str(head["order_id"]),
        status=_status(statuses),
        ordered_at=iso(head.get("created_at")),
        updated_at=iso(head.get("updated_at") or head.get("created_at")),
        lines=lines,
        total=rupiah(head.get("price")),
    )
