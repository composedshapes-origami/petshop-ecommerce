"""Shared plumbing for the real connectors: one httpx client, errors, money, time, JSON."""

import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, cast

import httpx

from app.integrations.marketplaces import (
    ChannelTokens,
    MarketplaceApiError,
    MarketplaceTokenError,
    MarketplaceUnavailableError,
)

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
WIB = timezone(timedelta(hours=7))


class HttpChannel:
    """Base for the real channels. `transport` lets tests answer with recorded responses."""

    platform: str

    def __init__(
        self,
        tokens: ChannelTokens | None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.tokens: ChannelTokens | None = tokens
        self._client = httpx.AsyncClient(timeout=TIMEOUT, transport=transport)

    def secret(self, key: str) -> str:
        if self.tokens is None or not self.tokens.secrets.get(key):
            raise MarketplaceTokenError(self.platform, "not connected")
        return self.tokens.secrets[key]

    def meta(self, key: str) -> str:
        """A non-secret id stored with the connection (shop id, cipher, seller code)."""
        if self.tokens is None or key not in self.tokens.extra:
            raise MarketplaceTokenError(self.platform, f"missing {key}")
        return self.tokens.extra[key]

    async def send(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        content: bytes | None = None,
        data: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        """The decoded JSON body. Network trouble and 5xx → MarketplaceUnavailableError."""
        try:
            response = await self._client.request(
                method, url, params=params, content=content, data=data, headers=headers
            )
        except httpx.HTTPError as exc:
            raise MarketplaceUnavailableError(self.platform, type(exc).__name__) from exc
        if response.status_code == 429 or response.status_code >= 500:
            raise MarketplaceUnavailableError(self.platform, f"HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            if response.status_code in (401, 403):
                raise MarketplaceTokenError(self.platform, f"HTTP {response.status_code}") from exc
            raise MarketplaceApiError(
                self.platform, f"HTTP {response.status_code}", response.text[:200]
            ) from exc

    async def aclose(self) -> None:
        await self._client.aclose()


def dumps(body: Any) -> bytes:
    """Compact JSON, signed byte for byte as sent."""
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()


def obj(value: Any) -> dict[str, Any]:
    """A JSON object, or {} for anything else (typed for strict Pyright)."""
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


def rows(value: Any) -> list[dict[str, Any]]:
    """The objects in a JSON array, or [] (typed for strict Pyright)."""
    if not isinstance(value, list):
        return []
    return [cast(dict[str, Any], r) for r in cast(list[object], value) if isinstance(r, dict)]


def rupiah(value: Any) -> int:
    """ "138250.00", 138250, "138,250.00" → 138250. Whole rupiah, half up (D16)."""
    if value is None or value == "":
        return 0
    try:
        return int(Decimal(str(value).replace(",", "")).quantize(Decimal(1), ROUND_HALF_UP))
    except InvalidOperation:
        return 0


def from_unix(value: Any) -> datetime:
    """Seconds or milliseconds since the epoch → aware UTC."""
    n = int(value or 0)
    if n > 10**12:
        n //= 1000
    return datetime.fromtimestamp(n, UTC)


def expiry(value: Any, now: datetime | None = None) -> datetime | None:
    """A lifetime in seconds, or an absolute Unix time (TikTok), → when it ends."""
    if value in (None, "", 0):
        return None
    n = int(value)
    if n > 10**9:
        return from_unix(n)
    return (now or datetime.now(UTC)) + timedelta(seconds=n)


def iso(value: str | None) -> datetime:
    """Lazada and Blibli dates: ISO 8601 with an offset, or WIB when there is none."""
    if not value:
        return datetime.now(UTC)
    # "2026-11-24 10:00:00 +0700" (Lazada) → "2026-11-24T10:00:00+0700"
    text = re.sub(r"\s+([+-]\d{2}:?\d{2})$", r"\1", value.strip()).replace(" ", "T", 1)
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=WIB)
    return parsed.astimezone(UTC)
