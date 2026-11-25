"""An in-memory platform for tests and local runs (D37). Production refuses it.

Connecting runs the real flow: `authorize_url` points straight back at our own callback
with a code, as if the seller clicked "Allow", so the browser path can be tried locally.
"""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from app.integrations.marketplaces import (
    ChannelListing,
    ChannelOrder,
    ChannelOrderLine,
    ChannelOrderStatus,
    ChannelTokens,
    ConnectMode,
    MarketplaceApiError,
    MarketplaceTokenError,
    MarketplaceUnavailableError,
    StockTarget,
)


class FakeMarketplaceChannel:
    connect_mode: ConnectMode = "oauth"

    def __init__(self, platform: str) -> None:
        self.platform = platform
        self.connect_mode = "credentials" if platform == "blibli" else "oauth"
        self._orders: dict[str, ChannelOrder] = {}
        self._listings: dict[str, ChannelListing] = {}
        self.pushed: list[tuple[str, int]] = []
        self.refreshes = 0
        self.fail: str | None = None
        """Set to make every call fail like an unreachable platform."""
        self.reject_tokens = 0
        """Refuse this many order calls as if the access token had expired."""

    def _check(self) -> None:
        if self.fail:
            raise MarketplaceUnavailableError(self.platform, self.fail)

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        return f"{redirect_uri}?{urlencode({'code': f'fake-{self.platform}', 'state': state})}"

    def _tokens(self) -> ChannelTokens:
        now = datetime.now(UTC)
        return ChannelTokens(
            secrets={"access_token": f"fake-token-{self.refreshes}", "refresh_token": "fake"},
            shop_id=f"fake-{self.platform}",
            shop_name="Toko Uji",
            access_expires_at=now + timedelta(hours=4),
            refresh_expires_at=now + timedelta(days=30),
        )

    async def exchange(self, params: Mapping[str, str], redirect_uri: str) -> ChannelTokens:
        self._check()
        if self.connect_mode == "oauth" and params.get("code") != f"fake-{self.platform}":
            raise MarketplaceApiError(self.platform, "callback", "kode salah")
        if self.connect_mode == "credentials" and not params.get("api_seller_key"):
            raise MarketplaceApiError(self.platform, "credentials", "API Seller Key kosong")
        return self._tokens()

    async def refresh(self) -> ChannelTokens:
        self._check()
        self.refreshes += 1
        return self._tokens()

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        self._check()
        if self.reject_tokens > 0:
            self.reject_tokens -= 1
            raise MarketplaceTokenError(self.platform, "expired")
        return sorted(
            (o for o in self._orders.values() if o.updated_at >= since),
            key=lambda o: o.updated_at,
        )

    async def push_stock(self, target: StockTarget) -> None:
        self._check()
        platform_sku, quantity = target.platform_sku, target.quantity
        self.pushed.append((platform_sku, quantity))
        old = self._listings.get(platform_sku)
        if old is not None:
            self._listings[platform_sku] = ChannelListing(
                old.platform_sku, old.platform_item_id, old.name, quantity, old.price
            )

    async def listings(self) -> list[ChannelListing]:
        self._check()
        return list(self._listings.values())

    # ---------------------------------------------------------------- test helpers

    def add_listing(
        self, platform_sku: str, stock: int, name: str = "", price: int | None = None
    ) -> None:
        self._listings[platform_sku] = ChannelListing(
            platform_sku, f"item-{platform_sku}", name or platform_sku, stock, price
        )

    def add_order(
        self,
        platform_order_id: str,
        lines: list[tuple[str, int, int]],
        status: ChannelOrderStatus = "paid",
        at: datetime | None = None,
    ) -> ChannelOrder:
        """`lines` = (platform_sku, quantity, unit_price). The platform's own stock drops too."""
        now = at or datetime.now(UTC)
        old = self._orders.get(platform_order_id)
        order = ChannelOrder(
            platform_order_id=platform_order_id,
            status=status,
            ordered_at=old.ordered_at if old else now,
            updated_at=now,
            lines=[
                ChannelOrderLine(sku, qty, price, f"item-{sku}", sku) for sku, qty, price in lines
            ],
            total=sum(qty * price for _, qty, price in lines),
        )
        self._orders[platform_order_id] = order
        if old is None:
            for sku, qty, price in lines:
                listing = self._listings.get(sku)
                if listing is None:
                    self.add_listing(sku, 0, price=price)
                else:
                    self._listings[sku] = ChannelListing(
                        sku, listing.platform_item_id, listing.name, listing.stock - qty, price
                    )
        return order

    def set_status(self, platform_order_id: str, status: ChannelOrderStatus) -> None:
        o = self._orders[platform_order_id]
        self._orders[platform_order_id] = ChannelOrder(
            o.platform_order_id, status, o.ordered_at, datetime.now(UTC), o.lines, o.total
        )
