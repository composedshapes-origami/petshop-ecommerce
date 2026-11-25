"""Blibli Seller API (R24, D44). No OAuth: the seller's own API Seller Key.

Auth, from Blibli's official PHP client (bliblidotcom/seller-api-client-php):
- `Authorization: Basic base64(client_id:client_key)` (our API client, from Blibli),
- `Api-Seller-Key: <the seller's key>` (Seller Center → Seller API Manager),
- `Signature` + `Signature-Time` only when the seller set a Signature Key: base64 of
  HMAC-SHA256(signature key, "METHOD\\nmd5(body)\\ncontent type\\ndate\\npath"), date as
  `Tue Nov 24 10:00:00 WIB 2026` in Asia/Jakarta, path after `/proxy` with `/mta` written
  as `/mtaapi`.
- Query on every call: storeId=10001, businessPartnerCode, merchantCode, storeCode,
  username, channelId, requestId (a UUID).

**The order-list, product-list and stock-update paths and their field names are NOT
verified** (Blibli's docs are behind a JavaScript page); they're in `PATHS` and the
`_parse_*` functions so the first sandbox call can correct them in one place. Blibli's
summary update takes a stock *difference*, so `push_stock` sends ours minus the last listed.
"""

import base64
import hashlib
import hmac
import time
import uuid
from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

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
    WIB,
    HttpChannel,
    dumps,
    from_unix,
    iso,
    obj,
    rows,
    rupiah,
)

PRODUCTION = "https://api.blibli.com/v2/proxy"
SANDBOX = "https://api-uata.gdn-app.com/v2/proxy"
PATHS = {
    # UNVERIFIED: check against Blibli's Seller API docs in the sandbox (D44).
    "orders": "/mta/api/businesspartner/v1/order/orderList",
    "products": "/mta/api/businesspartner/v1/product/getProductList",
    "update_stock": "/mta/api/businesspartner/v1/product/updateProductSummary",
}
PAGE = 50
STATUSES: dict[str, ChannelOrderStatus] = {
    "FP": "paid",  # waiting to be processed
    "PF": "paid",
    "CR": "paid",
    "PU": "paid",
    "OS": "shipped",
    "BP": "shipped",
    "D": "completed",
    "X": "cancelled",
    "CX": "cancelled",
}
# The least advanced status wins for an order whose items differ.
_ORDER: list[ChannelOrderStatus] = [
    "unpaid",
    "paid",
    "shipped",
    "completed",
    "returned",
    "cancelled",
]


def signature_date(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, WIB).strftime("%a %b %d %H:%M:%S WIB %Y")


def signature(key: str, method: str, path: str, body: bytes, ms: int) -> str:
    text = body.decode().replace("\r", "\\r").replace("\n", "\\n").strip()
    digest = hashlib.md5(text.encode()).hexdigest() if text else ""  # noqa: S324 (Blibli's scheme)
    content_type = "application/json" if method != "GET" else ""
    signed_path = path.replace("/mta", "/mtaapi", 1)
    message = f"{method}\n{digest}\n{content_type}\n{signature_date(ms)}\n{signed_path}"
    mac = hmac.new(key.encode(), message.encode(), hashlib.sha256).digest()
    return base64.b64encode(mac).decode()


class BlibliChannel(HttpChannel):
    platform = "blibli"
    connect_mode: ConnectMode = "credentials"

    def __init__(
        self,
        settings: Settings,
        tokens: ChannelTokens | None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(tokens, transport)
        basic = f"{settings.blibli_client_id or ''}:{settings.blibli_client_key or ''}"
        self.basic = base64.b64encode(basic.encode()).decode()
        self.channel_id = settings.blibli_channel_id
        self.host = SANDBOX if settings.marketplace_is_sandbox else PRODUCTION

    async def call(
        self, method: str, path: str, params: Mapping[str, Any] | None = None, body: Any = None
    ) -> dict[str, Any]:
        code = self.meta("business_partner_code")
        query = {
            "storeId": "10001",
            "businessPartnerCode": code,
            "merchantCode": code,
            "storeCode": code,
            "username": self.meta("username"),
            "channelId": self.channel_id,
            "requestId": str(uuid.uuid4()),
            **(params or {}),
        }
        content = dumps(body) if body is not None else b""
        headers = {
            "Authorization": f"Basic {self.basic}",
            "Api-Seller-Key": self.secret("api_seller_key"),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        key = self.tokens.secrets.get("signature_key", "") if self.tokens else ""
        if key:
            ms = int(time.time() * 1000)
            headers["Signature"] = signature(key, method, path, content, ms)
            headers["Signature-Time"] = str(ms)
        data = obj(
            await self.send(
                method, self.host + path, params=query, content=content or None, headers=headers
            )
        )
        if data.get("success") is False or data.get("errorCode"):
            error = str(data.get("errorCode") or "error")
            message = str(data.get("errorMessage") or error)
            if "UNAUTHORIZ" in error.upper() or "api seller key" in message.lower():
                raise MarketplaceTokenError(self.platform, message)
            raise MarketplaceApiError(self.platform, error, message)
        return data

    # ---------------------------------------------------------------- connecting

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        raise MarketplaceApiError(
            self.platform, "mode", "Blibli memakai API Seller Key, bukan OAuth"
        )

    async def exchange(self, params: Mapping[str, str], redirect_uri: str) -> ChannelTokens:
        """`params`: api_seller_key, business_partner_code, username, signature_key (optional).
        One small product call proves the keys before they're stored."""
        secrets = {"api_seller_key": params["api_seller_key"]}
        if params.get("signature_key"):
            secrets["signature_key"] = params["signature_key"]
        code = params["business_partner_code"]
        tokens = ChannelTokens(
            secrets=secrets,
            shop_id=code,
            shop_name=f"Blibli {code}",
            extra={"business_partner_code": code, "username": params["username"]},
        )
        self.tokens = tokens
        await self.call("GET", PATHS["products"], {"page": 0, "size": 1})
        return tokens

    async def refresh(self) -> ChannelTokens:
        """Seller keys don't expire; nothing to refresh."""
        current = self.tokens
        if current is None:
            raise MarketplaceTokenError(self.platform, "not connected")
        return current

    # ---------------------------------------------------------------- orders

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        found: list[dict[str, Any]] = []
        page = 0
        fmt = "%Y-%m-%d %H:%M:%S"
        end = datetime.now(UTC) + timedelta(minutes=1)
        while True:
            data = await self.call(
                "GET",
                PATHS["orders"],
                {
                    "filterStartDate": since.astimezone(WIB).strftime(fmt),
                    "filterEndDate": end.astimezone(WIB).strftime(fmt),
                    "page": page,
                    "size": PAGE,
                },
            )
            content = rows(data.get("content"))
            found += content
            total = int(obj(data.get("pageMetaData")).get("totalRecords") or 0)
            page += 1
            if not content or page * PAGE >= total:
                break
        return _parse_orders(found)

    # ---------------------------------------------------------------- listings and stock

    async def listings(self) -> list[ChannelListing]:
        out: list[ChannelListing] = []
        page = 0
        while True:
            data = await self.call("GET", PATHS["products"], {"page": page, "size": PAGE})
            content = rows(data.get("content"))
            out += [_parse_listing(p) for p in content]
            total = int(obj(data.get("pageMetaData")).get("totalRecords") or 0)
            page += 1
            if not content or page * PAGE >= total:
                break
        return out

    async def push_stock(self, target: StockTarget) -> None:
        if target.listed is None:
            raise MarketplaceApiError(
                self.platform, "stock", f"stok Blibli {target.platform_sku} belum diketahui"
            )
        delta = target.quantity - target.listed
        if delta == 0:
            return
        await self.call(
            "POST",
            PATHS["update_stock"],
            body={
                "merchantCode": self.meta("business_partner_code"),
                "productRequests": [
                    {"gdnSku": target.platform_item_id or target.platform_sku, "stock": delta}
                ],
            },
        )


# ---------------------------------------------------------------- response mapping (UNVERIFIED)


def _when(value: Any) -> datetime:
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        return from_unix(value)
    return iso(str(value) if value else None)


def _status(code: Any) -> ChannelOrderStatus:
    return STATUSES.get(str(code), "paid")


def _parse_orders(found: list[dict[str, Any]]) -> list[ChannelOrder]:
    """Blibli lists order items; group them into orders by orderNo."""
    by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in found:
        by_order[str(r.get("orderNo"))].append(r)
    out: list[ChannelOrder] = []
    for number, items in by_order.items():
        statuses: set[ChannelOrderStatus] = {_status(i.get("orderStatus")) for i in items}
        status = "cancelled" if statuses == {"cancelled"} else min(statuses, key=_ORDER.index)
        live = [i for i in items if _status(i.get("orderStatus")) != "cancelled"]
        lines = [
            ChannelOrderLine(
                platform_sku=str(i.get("merchantSku") or i.get("gdnSku")),
                quantity=int(i.get("qty") or i.get("quantity") or 1),
                unit_price=rupiah(i.get("finalPrice") or i.get("productPrice") or i.get("price")),
                platform_item_id=str(i.get("gdnSku") or ""),
                name=str(i.get("productName") or ""),
            )
            for i in live or items
        ]
        first = items[0]
        out.append(
            ChannelOrder(
                platform_order_id=number,
                status=status,
                ordered_at=_when(first.get("orderDate")),
                updated_at=_when(first.get("updatedDate") or first.get("orderDate")),
                lines=lines,
                total=sum(rupiah(i.get("totalPrice") or i.get("finalPrice")) for i in items),
            )
        )
    return out


def _parse_listing(p: dict[str, Any]) -> ChannelListing:
    return ChannelListing(
        platform_sku=str(p.get("merchantSku") or p.get("gdnSku")),
        platform_item_id=str(p.get("gdnSku") or ""),
        name=str(p.get("productName") or ""),
        stock=int(p.get("stockAvailableLv2") or p.get("stock") or 0),
        price=rupiah(p.get("salePrice") or p.get("price")) or None,
    )
