"""Marketplace channels behind one interface (R24, D40), like ShippingProvider (D10).

Each platform (TikTok Shop, Shopee, Tokopedia, Blibli, Lazada) will be one
`MarketplaceChannel`. Only `FakeMarketplaceChannel` exists today: real
connectors wait on the client's answer to open question 11 and each platform's
API approval. `CONNECTOR_NOTES` (and `docs/marketplace-connectors.md`) list
what each real one needs.

Our `stock` is the only stock (D9): platform sales come in through `orders()`
and become `marketplace_sale` stock movements; the balance goes back out
through `push_stock()`. Prices are never pushed (D40).
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol

from app.core.config import get_settings
from app.core.errors import AppError

ChannelOrderStatus = Literal["unpaid", "paid", "shipped", "completed", "cancelled", "returned"]
"""Platform statuses mapped onto ours. Only `cancelled` and `returned` give stock back."""


@dataclass(frozen=True)
class ChannelOrderLine:
    platform_sku: str
    quantity: int
    unit_price: int
    """What the buyer paid per unit, integer rupiah (D16)."""
    platform_item_id: str | None = None
    name: str = ""


@dataclass(frozen=True)
class ChannelOrder:
    platform_order_id: str
    status: ChannelOrderStatus
    ordered_at: datetime
    updated_at: datetime
    lines: list[ChannelOrderLine]
    total: int
    """Order total the buyer paid (goods, after platform and seller vouchers)."""


@dataclass(frozen=True)
class ChannelListing:
    platform_sku: str
    platform_item_id: str | None
    name: str
    stock: int
    price: int | None


@dataclass
class ChannelAccount:
    """What a connection gives back. Real connectors also return tokens to store encrypted."""

    shop_id: str
    shop_name: str
    extra: dict[str, str] = field(default_factory=lambda: {})


class MarketplaceChannel(Protocol):
    platform: str

    async def connect(self, authorization_code: str | None = None) -> ChannelAccount:
        """Finish the platform's own authorisation flow (OAuth-style for every platform)."""
        ...

    async def refresh_token(self) -> None: ...

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        """Orders created or changed since `since` (UTC)."""
        ...

    async def push_stock(self, platform_sku: str, quantity: int) -> None: ...

    async def listings(self) -> list[ChannelListing]: ...


class MarketplaceUnavailableError(AppError):
    def __init__(self, platform: str, detail: str = "") -> None:
        super().__init__(
            "MARKETPLACE_UNAVAILABLE",
            "Platform marketplace sedang tidak bisa dihubungi. Coba lagi nanti.",
            503,
            {"platform": platform, "reason": detail[:200]} if detail else {"platform": platform},
        )


class ConnectorMissingError(AppError):
    def __init__(self, platform: str) -> None:
        super().__init__(
            "MARKETPLACE_CONNECTOR_MISSING",
            "Konektor untuk platform ini belum dibuat. Butuh persetujuan akses API dari platform.",
            422,
            {"platform": platform},
        )


_fakes: dict[str, MarketplaceChannel] = {}


def get_marketplace_channel(platform: str) -> MarketplaceChannel:
    """The channel for a platform. MARKETPLACE_CHANNELS=fake serves in-memory platforms."""
    if get_settings().marketplace_channels == "fake":
        from app.integrations.marketplaces.fake import FakeMarketplaceChannel

        if platform not in _fakes:
            _fakes[platform] = FakeMarketplaceChannel(platform)
        return _fakes[platform]
    raise ConnectorMissingError(platform)


def has_connectors() -> bool:
    return get_settings().marketplace_channels != "none"


# What each real connector will need, before it can be written (D40, open question 11).
CONNECTOR_NOTES: dict[str, str] = {
    "tiktok_shop": (
        "TikTok Shop Partner Center app (seller in Indonesia), app key + secret, "
        "OAuth shop authorisation, signed requests; Order API, Product API (inventory), "
        "webhooks for order status. Also covers Tokopedia shops migrated to TikTok Shop."
    ),
    "shopee": (
        "Shopee Open Platform partner account (partner_id + partner key), shop authorisation "
        "link, HMAC-signed calls; v2.order.get_order_list/get_order_detail, "
        "v2.product.update_stock, push mechanism (webhooks). Access token 4 h, refresh 30 days."
    ),
    "tokopedia": (
        "Check first whether the shop now runs on TikTok Shop's API (Tokopedia joined TikTok "
        "Shop). If not: Tokopedia Open API fs_id + client credentials, order and stock "
        "endpoints, webhooks registered per fs_id."
    ),
    "blibli": (
        "Blibli Seller API (Blibli Seller Center → API integration): API key + seller code, "
        "order list/detail and product stock update endpoints; polling, no confirmed webhooks."
    ),
    "lazada": (
        "Lazada Open Platform app (Indonesia), app key + secret, seller OAuth, signed calls; "
        "GetOrders/GetOrderItems, UpdatePriceQuantity (stock only), Lazada push messages."
    ),
}
