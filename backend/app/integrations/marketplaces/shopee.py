"""Shopee Open Platform v2 (R24, D44).

Signing (v2): HMAC-SHA256 with the partner key over `partner_id + path + timestamp`
(public calls) or `partner_id + path + timestamp + access_token + shop_id` (shop calls),
lowercase hex, sent as `sign` with `partner_id`, `timestamp` (seconds) and, for shop calls,
`access_token` and `shop_id`. Access tokens last 4 hours and refresh tokens 30 days.

Shopee's redirect after authorisation only adds `code` and `shop_id`, so our `state` rides
in the redirect URL itself.
"""

import hashlib
import hmac
import time
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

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
from app.integrations.marketplaces.base import (
    HttpChannel,
    dumps,
    expiry,
    from_unix,
    obj,
    rows,
    rupiah,
)

PRODUCTION = "https://partner.shopeemobile.com"
SANDBOX = "https://openplatform.sandbox.test-stable.shopee.sg"
"""Shopee's current sandbox. Test keys from today's Console answer `error_sign` on the old
partner.test-stable.shopeemobile.com host (seen live 2026-12-17)."""
MAX_WINDOW = timedelta(days=15)
"""get_order_list accepts at most 15 days per call."""
REFRESH_LIFETIME = timedelta(days=30)

STATUSES: dict[str, ChannelOrderStatus] = {
    "UNPAID": "unpaid",
    "READY_TO_SHIP": "paid",
    "PROCESSED": "paid",
    "RETRY_SHIP": "paid",
    "IN_CANCEL": "paid",  # the buyer asked to cancel; the stock is held until Shopee decides
    "SHIPPED": "shipped",
    "TO_CONFIRM_RECEIVE": "shipped",
    "COMPLETED": "completed",
    "CANCELLED": "cancelled",
    "TO_RETURN": "returned",
}
TOKEN_ERRORS = {"error_auth", "invalid_access_token", "invalid_acceess_token", "error_token"}


class ShopeeChannel(HttpChannel):
    platform = "shopee"
    connect_mode: ConnectMode = "oauth"

    def __init__(
        self,
        settings: Settings,
        tokens: ChannelTokens | None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(tokens, transport)
        self.partner_id = int(settings.shopee_partner_id or 0)
        self.partner_key = (settings.shopee_partner_key or "").encode()
        self.host = SANDBOX if settings.marketplace_is_sandbox else PRODUCTION

    # ---------------------------------------------------------------- signing

    def sign(self, path: str, ts: int, access_token: str = "", shop_id: str = "") -> str:
        base = f"{self.partner_id}{path}{ts}{access_token}{shop_id}"
        return hmac.new(self.partner_key, base.encode(), hashlib.sha256).hexdigest()

    def _public_query(self, path: str) -> dict[str, Any]:
        ts = int(time.time())
        return {"partner_id": self.partner_id, "timestamp": ts, "sign": self.sign(path, ts)}

    def _check(self, body: Any) -> dict[str, Any]:
        data = obj(body)
        error = str(data.get("error") or "")
        if error:
            message = str(data.get("message") or error)
            if error in TOKEN_ERRORS or "access_token" in message.lower():
                raise MarketplaceTokenError(self.platform, message)
            raise MarketplaceApiError(self.platform, error, message)
        return data

    async def shop_call(
        self,
        method: str,
        path: str,
        params: Mapping[str, Any] | None = None,
        body: Any = None,
    ) -> dict[str, Any]:
        token, shop_id = self.secret("access_token"), self.meta("shop_id")
        ts = int(time.time())
        query = {
            "partner_id": self.partner_id,
            "timestamp": ts,
            "access_token": token,
            "shop_id": shop_id,
            "sign": self.sign(path, ts, token, shop_id),
            **(params or {}),
        }
        result = await self.send(
            method,
            self.host + path,
            params=query,
            content=dumps(body) if body is not None else None,
            headers={"Content-Type": "application/json"} if body is not None else None,
        )
        return self._check(result)

    # ---------------------------------------------------------------- connecting

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        path = "/api/v2/shop/auth_partner"
        redirect = f"{redirect_uri}?{urlencode({'state': state})}"
        query = {**self._public_query(path), "redirect": redirect}
        return f"{self.host}{path}?{urlencode(query)}"

    async def _token(self, path: str, body: dict[str, Any], shop_id: str) -> ChannelTokens:
        result = self._check(
            await self.send(
                "POST",
                self.host + path,
                params=self._public_query(path),
                content=dumps(body),
                headers={"Content-Type": "application/json"},
            )
        )
        now = datetime.now(UTC)
        tokens = ChannelTokens(
            secrets={
                "access_token": str(result["access_token"]),
                "refresh_token": str(result["refresh_token"]),
            },
            shop_id=shop_id,
            shop_name=self.tokens.shop_name if self.tokens else "",
            access_expires_at=expiry(result.get("expire_in"), now),
            refresh_expires_at=now + REFRESH_LIFETIME,
            extra={"shop_id": shop_id},
        )
        self.tokens = tokens
        return tokens

    async def exchange(self, params: Mapping[str, str], redirect_uri: str) -> ChannelTokens:
        code, shop_id = params.get("code", ""), params.get("shop_id", "")
        if not code or not shop_id.isdigit():
            raise MarketplaceApiError(self.platform, "callback", "code atau shop_id tidak ada")
        tokens = await self._token(
            "/api/v2/auth/token/get",
            {"code": code, "shop_id": int(shop_id), "partner_id": self.partner_id},
            shop_id,
        )
        info = await self.shop_call("GET", "/api/v2/shop/get_shop_info")
        tokens.shop_name = str(info.get("shop_name") or f"Shopee {shop_id}")
        return tokens

    async def refresh(self) -> ChannelTokens:
        shop_id = self.meta("shop_id")
        return await self._token(
            "/api/v2/auth/access_token/get",
            {
                "refresh_token": self.secret("refresh_token"),
                "shop_id": int(shop_id),
                "partner_id": self.partner_id,
            },
            shop_id,
        )

    # ---------------------------------------------------------------- orders

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        now = datetime.now(UTC)
        order_sns: list[str] = []
        start = since
        while start < now:
            end = min(start + MAX_WINDOW, now)
            cursor = ""
            while True:
                page = await self.shop_call(
                    "GET",
                    "/api/v2/order/get_order_list",
                    {
                        "time_range_field": "update_time",
                        "time_from": int(start.timestamp()),
                        "time_to": int(end.timestamp()),
                        "page_size": 100,
                        "cursor": cursor,
                    },
                )
                response = obj(page.get("response"))
                order_sns += [str(o["order_sn"]) for o in rows(response.get("order_list"))]
                if not response.get("more"):
                    break
                cursor = str(response.get("next_cursor") or "")
            start = end
        out: list[ChannelOrder] = []
        unique = list(dict.fromkeys(order_sns))
        for i in range(0, len(unique), 50):
            detail = await self.shop_call(
                "GET",
                "/api/v2/order/get_order_detail",
                {
                    "order_sn_list": ",".join(unique[i : i + 50]),
                    "response_optional_fields": "item_list,total_amount",
                },
            )
            response = obj(detail.get("response"))
            out += [_parse_order(o) for o in rows(response.get("order_list"))]
        return out

    # ---------------------------------------------------------------- listings and stock

    async def listings(self) -> list[ChannelListing]:
        item_ids: list[int] = []
        offset = 0
        while True:
            page = await self.shop_call(
                "GET",
                "/api/v2/product/get_item_list",
                {"offset": offset, "page_size": 100, "item_status": "NORMAL"},
            )
            response = obj(page.get("response"))
            item_ids += [int(i["item_id"]) for i in rows(response.get("item"))]
            if not response.get("has_next_page"):
                break
            offset = int(response.get("next_offset") or offset + 100)
        out: list[ChannelListing] = []
        for i in range(0, len(item_ids), 50):
            info = await self.shop_call(
                "GET",
                "/api/v2/product/get_item_base_info",
                {"item_id_list": ",".join(str(x) for x in item_ids[i : i + 50])},
            )
            for item in rows(obj(info.get("response")).get("item_list")):
                if item.get("has_model"):
                    models = await self.shop_call(
                        "GET", "/api/v2/product/get_model_list", {"item_id": item["item_id"]}
                    )
                    for model in rows(obj(models.get("response")).get("model")):
                        out.append(_parse_listing(item, model))
                else:
                    out.append(_parse_listing(item, None))
        return out

    async def push_stock(self, target: StockTarget) -> None:
        item_id, _, model_id = (target.platform_item_id or "").partition(":")
        if not item_id.isdigit():
            raise MarketplaceApiError(
                self.platform, "item_id", f"{target.platform_sku} tanpa item_id"
            )
        result = await self.shop_call(
            "POST",
            "/api/v2/product/update_stock",
            body={
                "item_id": int(item_id),
                "stock_list": [
                    {
                        "model_id": int(model_id or 0),
                        "seller_stock": [{"stock": max(target.quantity, 0)}],
                    }
                ],
            },
        )
        failures = rows(obj(result.get("response")).get("failure_list"))
        if failures:
            reason = str(failures[0].get("failed_reason") or failures[0])
            raise MarketplaceApiError(self.platform, "update_stock", reason)


# ---------------------------------------------------------------- response mapping


def _parse_order(o: dict[str, Any]) -> ChannelOrder:
    lines: list[ChannelOrderLine] = []
    for i in rows(o.get("item_list")):
        ids = f"{i['item_id']}:{i.get('model_id', 0)}"
        lines.append(
            ChannelOrderLine(
                platform_sku=str(i.get("model_sku") or i.get("item_sku") or ids),
                quantity=int(i.get("model_quantity_purchased") or 1),
                unit_price=rupiah(i.get("model_discounted_price") or i.get("model_original_price")),
                platform_item_id=ids,
                name=str(i.get("item_name") or ""),
            )
        )
    return ChannelOrder(
        platform_order_id=str(o["order_sn"]),
        status=STATUSES.get(str(o.get("order_status")), "paid"),
        ordered_at=from_unix(o.get("create_time")),
        updated_at=from_unix(o.get("update_time") or o.get("create_time")),
        lines=lines,
        total=rupiah(o.get("total_amount")),
    )


def _stock(info: dict[str, Any]) -> int:
    stock_info = obj(info.get("stock_info_v2"))
    seller = rows(stock_info.get("seller_stock"))
    if seller:
        return sum(int(s.get("stock") or 0) for s in seller)
    return int(obj(stock_info.get("summary_info")).get("total_available_stock") or 0)


def _parse_listing(item: dict[str, Any], model: dict[str, Any] | None) -> ChannelListing:
    m = model or {}
    source = model or item
    ids = f"{item['item_id']}:{m.get('model_id', 0)}"
    prices = rows(source.get("price_info"))
    return ChannelListing(
        platform_sku=str(m.get("model_sku") or item.get("item_sku") or ids),
        platform_item_id=ids,
        name=str(item.get("item_name") or ""),
        stock=_stock(source),
        price=rupiah(prices[0].get("current_price")) if prices else None,
    )
