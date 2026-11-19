"""An in-memory platform for tests and local runs (D37). Production refuses it."""

from datetime import UTC, datetime

from app.integrations.marketplaces import (
    ChannelAccount,
    ChannelListing,
    ChannelOrder,
    ChannelOrderLine,
    ChannelOrderStatus,
)


class FakeMarketplaceChannel:
    def __init__(self, platform: str) -> None:
        self.platform = platform
        self._orders: dict[str, ChannelOrder] = {}
        self._listings: dict[str, ChannelListing] = {}
        self.pushed: list[tuple[str, int]] = []
        self.fail: str | None = None
        """Set to make every call fail like an unreachable platform."""

    def _check(self) -> None:
        if self.fail:
            from app.integrations.marketplaces import MarketplaceUnavailableError

            raise MarketplaceUnavailableError(self.platform, self.fail)

    async def connect(self, authorization_code: str | None = None) -> ChannelAccount:
        self._check()
        return ChannelAccount(shop_id=f"fake-{self.platform}", shop_name="Toko Uji")

    async def refresh_token(self) -> None:
        self._check()

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        self._check()
        return sorted(
            (o for o in self._orders.values() if o.updated_at >= since),
            key=lambda o: o.updated_at,
        )

    async def push_stock(self, platform_sku: str, quantity: int) -> None:
        self._check()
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
