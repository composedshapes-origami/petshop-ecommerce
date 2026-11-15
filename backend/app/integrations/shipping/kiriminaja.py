"""KiriminAja Mitra API client (D10). https://developer.kiriminaja.com

- Auth: `Authorization: Bearer <KIRIMINAJA_API_KEY>`.
- Sandbox `https://tdev.kiriminaja.com` (10 requests a minute), production
  `https://client.kiriminaja.com`. Sandbox unless APP_ENV=production, or as
  KIRIMINAJA_SANDBOX says.
- Every endpoint is a POST that answers `{"status": bool, "text": …, ...}`.
  Area IDs come back as numbers; we keep them as strings.
"""

import logging
from typing import Any, cast

import httpx

from app.core.config import Settings
from app.integrations.shipping import Area, RateQuote, ShippingUnavailableError

log = logging.getLogger(__name__)

SANDBOX_URL = "https://tdev.kiriminaja.com"
PRODUCTION_URL = "https://client.kiriminaja.com"


def _int(value: object) -> int:
    """Prices arrive as numeric strings ("12000"); keep the amount unchanged."""
    if isinstance(value, bool):
        raise ValueError("bool is not a price")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        return int(text.split(".")[0]) if text.replace(".", "", 1).isdigit() else int(text)
    raise ValueError(f"not a number: {value!r}")


def _rows(value: object) -> list[dict[str, Any]]:
    """The dict rows of a JSON list; anything else is dropped."""
    if not isinstance(value, list):
        return []
    return [cast(dict[str, Any], r) for r in cast(list[object], value) if isinstance(r, dict)]


def _text(data: object) -> str:
    if not isinstance(data, dict):
        return ""
    d = cast(dict[str, Any], data)
    return str(d.get("text") or d.get("message") or "")


def parse_rates(body: dict[str, Any]) -> list[RateQuote]:
    """`results` of `/api/mitra/v6.1/shipping_price`. Rows that don't parse are skipped."""
    quotes: list[RateQuote] = []
    for r in _rows(body.get("results")):
        try:
            quotes.append(
                RateQuote(
                    courier_code=str(r["service"]).lower(),
                    service_code=str(r["service_type"]),
                    service_name=str(r.get("service_name") or r["service_type"]),
                    group=str(r.get("group") or "").lower(),
                    cost=_int(r["cost"]),
                    etd=str(r.get("etd") or ""),
                )
            )
        except KeyError, ValueError:
            log.warning("kiriminaja: skipped a rate row it couldn't read")
    return quotes


class KiriminAjaProvider:
    name = "kiriminaja"

    def __init__(self, settings: Settings) -> None:
        self._key = settings.kiriminaja_api_key
        self._base = SANDBOX_URL if settings.kiriminaja_is_sandbox else PRODUCTION_URL

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        if not self._key:
            raise ShippingUnavailableError("KIRIMINAJA_API_KEY is not set")
        try:
            async with httpx.AsyncClient(base_url=self._base, timeout=15) as client:
                res = await client.post(
                    path, json=body, headers={"Authorization": f"Bearer {self._key}"}
                )
        except httpx.HTTPError as exc:
            log.warning("kiriminaja %s failed: %s", path, type(exc).__name__)
            raise ShippingUnavailableError(type(exc).__name__) from exc
        if res.status_code == 429 or res.is_redirect:
            # The sandbox (10 requests a minute) answers its limit with a 302 to its home page.
            log.warning("kiriminaja %s: rate limited (HTTP %s)", path, res.status_code)
            raise ShippingUnavailableError(f"rate limited by KiriminAja (HTTP {res.status_code})")
        try:
            data: Any = res.json()
        except ValueError as exc:
            raise ShippingUnavailableError(f"HTTP {res.status_code}, not JSON") from exc
        if res.status_code != 200 or not isinstance(data, dict) or data.get("status") is not True:  # pyright: ignore[reportUnknownMemberType]
            text = _text(cast(object, data))
            log.warning("kiriminaja %s answered %s: %s", path, res.status_code, text[:120])
            raise ShippingUnavailableError(f"HTTP {res.status_code} {text}")
        return data  # pyright: ignore[reportUnknownVariableType]

    @staticmethod
    def _areas(data: dict[str, Any], name_field: str) -> list[Area]:
        out: list[Area] = []
        for r in _rows(data.get("datas")):
            if r.get("id") is not None:
                postal = r.get("postal_code")
                out.append(
                    Area(
                        id=str(r["id"]),
                        name=str(r.get(name_field) or "").strip(),
                        postal_code=str(postal) if postal else None,
                    )
                )
        return sorted(out, key=lambda a: a.name)

    async def provinces(self) -> list[Area]:
        return self._areas(await self._post("/api/mitra/province", {}), "provinsi_name")

    async def cities(self, province_id: str) -> list[Area]:
        data = await self._post("/api/mitra/city", {"provinsi_id": int(province_id)})
        return self._areas(data, "kabupaten_name")

    async def districts(self, city_id: str) -> list[Area]:
        data = await self._post("/api/mitra/kecamatan", {"kabupaten_id": int(city_id)})
        return self._areas(data, "kecamatan_name")

    async def rates(
        self, origin_district_id: str, destination_district_id: str, weight_grams: int, value: int
    ) -> list[RateQuote]:
        data = await self._post(
            "/api/mitra/v6.1/shipping_price",
            {
                "origin": int(origin_district_id),
                "destination": int(destination_district_id),
                "weight": weight_grams,
                "item_value": value,
                "insurance": 0,
            },
        )
        return parse_rates(data)
