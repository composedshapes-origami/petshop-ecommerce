"""Marketplace channels behind one interface (R24, D40, D44), like ShippingProvider (D10).

One `MarketplaceChannel` per platform:

- `shopee.py`: Shopee Open Platform v2.
- `tiktok.py`: TikTok Shop Partner API 202309. Tokopedia shops use the same API since
  Tokopedia's own Open API was retired (2025), so `tokopedia` is this class too.
- `lazada.py`: Lazada Open Platform (Indonesia).
- `blibli.py`: Blibli Seller API. No OAuth: the seller's own API key is entered once.
- `fake.py`: in memory, for tests and local runs (MARKETPLACE_CHANNELS=fake).

With MARKETPLACE_CHANNELS=live a platform is available once its app keys are set.
Our `stock` is the only stock (D9): platform sales come in through `orders()` and become
`marketplace_sale` stock movements; the balance goes back out through `push_stock()`.
Prices are never pushed (D40).

**Verify against each platform's sandbox before relying on it.** Request signing follows
each platform's published scheme; the response field names are in one `_parse_*` place
per connector so a difference is a one-line fix. docs/marketplace-connectors.md lists
what was checked and what wasn't.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol

from app.core.config import Settings, get_settings
from app.core.errors import AppError

ChannelOrderStatus = Literal["unpaid", "paid", "shipped", "completed", "cancelled", "returned"]
"""Platform statuses mapped onto ours. Only `cancelled` and `returned` give stock back."""
ConnectMode = Literal["oauth", "credentials"]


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
    """The platform's own ids for this SKU, joined with `:`, as `push_stock` needs them."""
    name: str
    stock: int
    price: int | None


@dataclass(frozen=True)
class StockTarget:
    platform_sku: str
    platform_item_id: str | None
    quantity: int
    """Our balance, the new stock to show on the platform."""
    listed: int | None
    """What the platform showed last (Blibli's update takes a difference)."""


@dataclass
class ChannelTokens:
    """What connecting gives back. `secrets` is stored encrypted, `extra` in plain JSON."""

    secrets: dict[str, str]
    shop_id: str
    shop_name: str
    access_expires_at: datetime | None = None
    refresh_expires_at: datetime | None = None
    extra: dict[str, str] = field(default_factory=lambda: {})


class MarketplaceChannel(Protocol):
    platform: str
    connect_mode: ConnectMode

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        """Where the SUPERADMIN goes to approve the app (oauth mode)."""
        ...

    async def exchange(self, params: Mapping[str, str], redirect_uri: str) -> ChannelTokens:
        """The callback's query (oauth) or the entered keys (credentials) → tokens."""
        ...

    async def refresh(self) -> ChannelTokens: ...

    async def orders(self, since: datetime) -> list[ChannelOrder]:
        """Orders created or changed since `since` (UTC)."""
        ...

    async def listings(self) -> list[ChannelListing]: ...

    async def push_stock(self, target: StockTarget) -> None: ...


class MarketplaceUnavailableError(AppError):
    def __init__(self, platform: str, detail: str = "") -> None:
        super().__init__(
            "MARKETPLACE_UNAVAILABLE",
            "Platform marketplace sedang tidak bisa dihubungi. Coba lagi nanti.",
            503,
            {"platform": platform, "reason": detail[:200]} if detail else {"platform": platform},
        )


class MarketplaceApiError(AppError):
    """The platform answered with an error that retrying won't fix."""

    def __init__(self, platform: str, code: str, message: str) -> None:
        super().__init__(
            "MARKETPLACE_API_ERROR",
            f"Platform menolak permintaan: {message[:200]}",
            502,
            {"platform": platform, "platform_code": code[:60]},
        )


class MarketplaceTokenError(AppError):
    """The access token is invalid or expired: refresh, or the SUPERADMIN reconnects."""

    def __init__(self, platform: str, detail: str = "") -> None:
        super().__init__(
            "MARKETPLACE_TOKEN_EXPIRED",
            "Koneksi ke platform kedaluwarsa. SUPERADMIN perlu menghubungkan ulang.",
            401,
            {"platform": platform, "reason": detail[:200]},
        )


class ConnectorMissingError(AppError):
    def __init__(self, platform: str) -> None:
        super().__init__(
            "MARKETPLACE_CONNECTOR_MISSING",
            "Konektor platform ini belum aktif: kunci aplikasinya belum diisi di server.",
            422,
            {"platform": platform},
        )


def connector_configured(platform: str, settings: Settings | None = None) -> bool:
    s = settings or get_settings()
    if s.marketplace_channels == "fake":
        return True
    if s.marketplace_channels != "live":
        return False
    return {
        "shopee": bool(s.shopee_partner_id and s.shopee_partner_key),
        "tiktok_shop": bool(s.tiktok_shop_app_key and s.tiktok_shop_app_secret),
        "tokopedia": bool(s.tiktok_shop_app_key and s.tiktok_shop_app_secret),
        "lazada": bool(s.lazada_app_key and s.lazada_app_secret),
        "blibli": bool(s.blibli_client_id and s.blibli_client_key),
    }.get(platform, False)


def connect_mode(platform: str) -> ConnectMode:
    return "credentials" if platform == "blibli" else "oauth"


_fakes: dict[str, MarketplaceChannel] = {}


def get_marketplace_channel(
    platform: str, tokens: ChannelTokens | None = None
) -> MarketplaceChannel:
    """The channel for a platform, carrying the shop's tokens once it is connected."""
    settings = get_settings()
    if settings.marketplace_channels == "fake":
        from app.integrations.marketplaces.fake import FakeMarketplaceChannel

        if platform not in _fakes:
            _fakes[platform] = FakeMarketplaceChannel(platform)
        return _fakes[platform]
    if not connector_configured(platform, settings):
        raise ConnectorMissingError(platform)
    if platform == "shopee":
        from app.integrations.marketplaces.shopee import ShopeeChannel

        return ShopeeChannel(settings, tokens)
    if platform in ("tiktok_shop", "tokopedia"):
        from app.integrations.marketplaces.tiktok import TikTokShopChannel

        return TikTokShopChannel(settings, tokens, platform=platform)
    if platform == "lazada":
        from app.integrations.marketplaces.lazada import LazadaChannel

        return LazadaChannel(settings, tokens)
    if platform == "blibli":
        from app.integrations.marketplaces.blibli import BlibliChannel

        return BlibliChannel(settings, tokens)
    raise ConnectorMissingError(platform)


# Shown on each platform card in A19. The callback URL is the same for every platform.
_CALLBACK = "<shop>/api/v1/marketplace/callback"
CONNECTOR_NOTES: dict[str, str] = {
    "tiktok_shop": (
        "TikTok Shop Partner Center app (Indonesia): TIKTOK_SHOP_APP_KEY + "
        f"TIKTOK_SHOP_APP_SECRET, redirect URL {_CALLBACK}."
    ),
    "shopee": (
        "Shopee Open Platform partner: SHOPEE_PARTNER_ID + SHOPEE_PARTNER_KEY, redirect "
        "domain = the shop's domain. Access token 4 hours, refreshed automatically."
    ),
    "tokopedia": (
        "Tokopedia runs on TikTok Shop's API since 2025: same app as TikTok Shop. If the "
        "seller has several shops, set TOKOPEDIA_SHOP_CODE."
    ),
    "blibli": (
        "Blibli API client: BLIBLI_CLIENT_ID + BLIBLI_CLIENT_KEY. The seller's API Seller Key "
        "(Seller Center → Seller API Manager) is entered here when connecting."
    ),
    "lazada": (
        "Lazada Open Platform app (Indonesia): LAZADA_APP_KEY + LAZADA_APP_SECRET, callback "
        f"{_CALLBACK}."
    ),
}
