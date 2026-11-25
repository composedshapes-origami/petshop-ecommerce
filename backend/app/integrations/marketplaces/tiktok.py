"""TikTok Shop Partner API 202309, for TikTok Shop and Tokopedia shops (R24, D44).

Tokopedia's own Open API was retired in 2025: Tokopedia shops are now managed through
TikTok Shop's Partner Center and APIs, so one class serves both platforms. Each is its own
connection; the shop is picked from the authorised shops by TIKTOK_SHOP_SHOP_CODE /
TOKOPEDIA_SHOP_CODE when the seller account has more than one.

Signing: query parameters except `sign` and `access_token`, sorted by name, each as
`key + value`, prefixed with the request path; for non-GET requests the raw JSON body is
appended; the whole string is wrapped in the app secret on both sides and HMAC-SHA256'd
with the app secret, lowercase hex. The access token travels in `x-tts-access-token`.
"""

import hashlib
import hmac
import time
from collections import Counter
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import Settings
from app.core.errors import AppError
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
from app.integrations.marketplaces.base import (
    HttpChannel,
    dumps,
    expiry,
    from_unix,
    obj,
    rows,
    rupiah,
)

API = "https://open-api.tiktokglobalshop.com"
AUTH = "https://auth.tiktok-shops.com"
VERSION = "202309"

STATUSES: dict[str, ChannelOrderStatus] = {
    "UNPAID": "unpaid",
    "ON_HOLD": "paid",
    "AWAITING_SHIPMENT": "paid",
    "AWAITING_COLLECTION": "paid",
    "PARTIALLY_SHIPPING": "shipped",
    "IN_TRANSIT": "shipped",
    "DELIVERED": "completed",
    "COMPLETED": "completed",
    "CANCELLED": "cancelled",
}


class TikTokShopChannel(HttpChannel):
    connect_mode: ConnectMode = "oauth"

    def __init__(
        self,
        settings: Settings,
        tokens: ChannelTokens | None,
        transport: httpx.AsyncBaseTransport | None = None,
        *,
        platform: str = "tiktok_shop",
    ) -> None:
        super().__init__(tokens, transport)
        self.platform = platform
        self.app_key = settings.tiktok_shop_app_key or ""
        self.app_secret = settings.tiktok_shop_app_secret or ""
        self.auth_url = settings.tiktok_shop_auth_url
        self.shop_code = (
            settings.tokopedia_shop_code
            if platform == "tokopedia"
            else settings.tiktok_shop_shop_code
        )

    def sign(self, path: str, query: Mapping[str, Any], body: bytes = b"") -> str:
        params = {k: v for k, v in query.items() if k not in ("sign", "access_token")}
        text = path + "".join(f"{k}{params[k]}" for k in sorted(params)) + body.decode()
        wrapped = f"{self.app_secret}{text}{self.app_secret}"
        return hmac.new(self.app_secret.encode(), wrapped.encode(), hashlib.sha256).hexdigest()

    async def call(
        self,
        method: str,
        path: str,
        params: Mapping[str, Any] | None = None,
        body: Any = None,
        *,
        shop: bool = True,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {
            "app_key": self.app_key,
            "timestamp": int(time.time()),
            **{k: v for k, v in (params or {}).items() if v not in (None, "")},
        }
        if shop:
            query["shop_cipher"] = self.meta("shop_cipher")
        content = dumps(body) if body is not None else b""
        query["sign"] = self.sign(path, query, content if method != "GET" else b"")
        result = await self.send(
            method,
            API + path,
            params=query,
            content=content or None,
            headers={
                "x-tts-access-token": self.secret("access_token"),
                "Content-Type": "application/json",
            },
        )
        return self._check(result)

    def _check(self, body: Any) -> dict[str, Any]:
        result = obj(body)
        code = str(result.get("code", 0))
        if code != "0":
            message = str(result.get("message") or code)
            if code[:3] in ("105", "360"):
                raise MarketplaceTokenError(self.platform, message)
            raise MarketplaceApiError(self.platform, code, message)
        return obj(result.get("data"))

    # ---------------------------------------------------------------- connecting

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        # The redirect URL is registered on the app in Partner Center, not sent here.
        return f"{self.auth_url}?{urlencode({'app_key': self.app_key, 'state': state})}"

    async def _token(self, path: str, extra: dict[str, str]) -> dict[str, Any]:
        result = await self.send(
            "GET",
            AUTH + path,
            params={"app_key": self.app_key, "app_secret": self.app_secret, **extra},
        )
        return self._check(result)

    def _tokens(self, data: dict[str, Any], shop: dict[str, str]) -> ChannelTokens:
        now = datetime.now(UTC)
        tokens = ChannelTokens(
            secrets={
                "access_token": str(data["access_token"]),
                "refresh_token": str(data["refresh_token"]),
            },
            shop_id=shop["id"],
            shop_name=shop["name"],
            access_expires_at=expiry(data.get("access_token_expire_in"), now),
            refresh_expires_at=expiry(data.get("refresh_token_expire_in"), now),
            extra={"shop_cipher": shop["cipher"], "shop_code": shop["code"]},
        )
        self.tokens = tokens
        return tokens

    async def exchange(self, params: Mapping[str, str], redirect_uri: str) -> ChannelTokens:
        code = params.get("code") or params.get("auth_code") or ""
        if not code:
            raise MarketplaceApiError(self.platform, "callback", "code tidak ada")
        data = await self._token(
            "/api/v2/token/get", {"auth_code": code, "grant_type": "authorized_code"}
        )
        # The token alone can list the authorised shops; pick ours, then keep its cipher.
        self.tokens = ChannelTokens(
            secrets={"access_token": str(data["access_token"])}, shop_id="", shop_name=""
        )
        shops = await self.call("GET", f"/authorization/{VERSION}/shops", shop=False)
        return self._tokens(data, self._pick(rows(shops.get("shops"))))

    def _pick(self, shops: list[dict[str, Any]]) -> dict[str, str]:
        found = [
            {
                "id": str(s.get("id", "")),
                "name": str(s.get("name", "")),
                "cipher": str(s.get("cipher", "")),
                "code": str(s.get("code", "")),
            }
            for s in shops
        ]
        if self.shop_code:
            found = [r for r in found if r["code"] == self.shop_code]
        if len(found) == 1:
            return found[0]
        raise AppError(
            "MARKETPLACE_SHOP_AMBIGUOUS",
            "Akun penjual ini punya beberapa toko. Isi kode toko di server, lalu hubungkan ulang.",
            422,
            {
                "platform": self.platform,
                "shops": [f"{r['name']} ({r['code']})" for r in found],
                "setting": "TOKOPEDIA_SHOP_CODE"
                if self.platform == "tokopedia"
                else "TIKTOK_SHOP_SHOP_CODE",
            },
        )

    async def refresh(self) -> ChannelTokens:
        current = self.tokens
        if current is None:
            raise MarketplaceTokenError(self.platform, "not connected")
        data = await self._token(
            "/api/v2/token/refresh",
            {"refresh_token": self.secret("refresh_token"), "grant_type": "refresh_token"},
        )
        shop = {
            "id": current.shop_id,
            "name": current.shop_name,
            "cipher": self.meta("shop_cipher"),
            "code": current.extra.get("shop_code", ""),
        }
        return self._tokens(data, shop)

    # ---------------------------------------------------------------- orders

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        out: list[ChannelOrder] = []
        token = ""
        body = {"update_time_ge": int(since.timestamp()), "update_time_lt": int(time.time())}
        while True:
            data = await self.call(
                "POST",
                f"/order/{VERSION}/orders/search",
                {
                    "page_size": 50,
                    "sort_field": "update_time",
                    "sort_order": "ASC",
                    "page_token": token,
                },
                body,
            )
            out += [_parse_order(o) for o in rows(data.get("orders"))]
            token = str(data.get("next_page_token") or "")
            if not token:
                break
        return out

    # ---------------------------------------------------------------- listings and stock

    async def listings(self) -> list[ChannelListing]:
        out: list[ChannelListing] = []
        token = ""
        while True:
            data = await self.call(
                "POST",
                f"/product/{VERSION}/products/search",
                {"page_size": 100, "page_token": token},
                {"status": "ACTIVATE"},
            )
            for p in rows(data.get("products")):
                for s in rows(p.get("skus")):
                    stock = rows(s.get("inventory")) or [{}]
                    price = obj(s.get("price"))
                    sale = price.get("sale_price") or price.get("tax_exclusive_price")
                    out.append(
                        ChannelListing(
                            platform_sku=str(s.get("seller_sku") or s.get("id")),
                            platform_item_id=(
                                f"{p.get('id')}:{s.get('id')}:{stock[0].get('warehouse_id', '')}"
                            ),
                            name=str(p.get("title") or ""),
                            stock=sum(int(w.get("quantity") or 0) for w in stock),
                            price=rupiah(sale) or None,
                        )
                    )
            token = str(data.get("next_page_token") or "")
            if not token:
                break
        return out

    async def push_stock(self, target: StockTarget) -> None:
        product_id, sku_id, warehouse_id = ((target.platform_item_id or "") + "::").split(":")[:3]
        if not product_id or not sku_id:
            raise MarketplaceApiError(
                self.platform, "ids", f"{target.platform_sku} tanpa id produk"
            )
        inventory: dict[str, Any] = {"quantity": max(target.quantity, 0)}
        if warehouse_id:
            inventory["warehouse_id"] = warehouse_id
        await self.call(
            "POST",
            f"/product/{VERSION}/products/{product_id}/inventory/update",
            body={"skus": [{"id": sku_id, "inventory": [inventory]}]},
        )


# ---------------------------------------------------------------- response mapping


def _sku(item: dict[str, Any]) -> str:
    return str(item.get("seller_sku") or item.get("sku_id"))


def _parse_order(o: dict[str, Any]) -> ChannelOrder:
    items = rows(o.get("line_items"))
    live = [
        i for i in items if not i.get("is_cancelled") and i.get("display_status") != "CANCELLED"
    ]
    use = live or items
    counts: Counter[str] = Counter()
    for i in use:
        counts[_sku(i)] += int(i.get("quantity") or 1)
    first = {_sku(i): i for i in use}
    lines = [
        ChannelOrderLine(
            platform_sku=sku,
            quantity=qty,
            unit_price=rupiah(first[sku].get("sale_price") or first[sku].get("original_price")),
            platform_item_id=f"{first[sku].get('product_id', '')}:{first[sku].get('sku_id', '')}",
            name=str(first[sku].get("product_name") or ""),
        )
        for sku, qty in counts.items()
    ]
    return ChannelOrder(
        platform_order_id=str(o["id"]),
        status=STATUSES.get(str(o.get("status")), "paid"),
        ordered_at=from_unix(o.get("create_time")),
        updated_at=from_unix(o.get("update_time") or o.get("create_time")),
        lines=lines,
        total=rupiah(obj(o.get("payment")).get("total_amount")),
    )
