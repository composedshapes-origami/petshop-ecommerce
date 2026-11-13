"""Shipping behind one small interface (D10). Services depend on ShippingProvider.

`KiriminAjaProvider` talks to KiriminAja; `FakeShippingProvider` serves a few
made-up areas and prices for tests and local runs. Pickup booking and tracking
come later (open question 9), so the interface has only what checkout needs.
"""

from dataclasses import dataclass
from typing import Protocol

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class Area:
    """A coverage area: province, city or district. IDs are the provider's (D10)."""

    id: str
    name: str
    postal_code: str | None = None


@dataclass(frozen=True)
class RateQuote:
    """One courier service's price for a route and weight."""

    courier_code: str
    """e.g. `jne`, `sicepat`."""
    service_code: str
    """e.g. `REG23`. Sent back unchanged when booking."""
    service_name: str
    group: str
    """The provider's own grouping (KiriminAja: regular, next_day, same_day, cargo, …)."""
    cost: int
    etd: str
    """Days, as the courier states it, e.g. `2-3`."""


class ShippingUnavailableError(AppError):
    def __init__(self, detail: str = "") -> None:
        super().__init__(
            "SHIPPING_UNAVAILABLE",
            "Layanan pengiriman sedang tidak bisa dihubungi. Coba lagi sebentar.",
            503,
            {"reason": detail[:200]} if detail else None,
        )


class ShippingProvider(Protocol):
    name: str

    async def provinces(self) -> list[Area]: ...
    async def cities(self, province_id: str) -> list[Area]: ...
    async def districts(self, city_id: str) -> list[Area]: ...
    async def rates(
        self, origin_district_id: str, destination_district_id: str, weight_grams: int, value: int
    ) -> list[RateQuote]: ...


_provider: ShippingProvider | None = None


def get_shipping_provider() -> ShippingProvider:
    global _provider
    if _provider is None:
        settings = get_settings()
        if settings.shipping_provider == "fake":
            from app.integrations.shipping.fake import FakeShippingProvider

            _provider = FakeShippingProvider()
        else:
            from app.integrations.shipping.kiriminaja import KiriminAjaProvider

            _provider = KiriminAjaProvider(settings)
    return _provider
