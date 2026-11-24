"""First-party ad attribution: where an order's customer first came from (R26, D42).

The storefront keeps the first UTM / click-ID landing of the last 30 days in
the browser and sends it with checkout. It is stored on the order only, for
the owner's "which ads sell" report, and never used to profile anyone.

Bad input never blocks a sale: every field is cleaned or dropped, never refused.
"""

import re
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict

UTM_MAX = 100
CLICK_ID_MAX = 255
LANDING_MAX = 200

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_CLICK_ID = re.compile(r"^[A-Za-z0-9_.\-]+$")


def _clean(max_len: int, lower: bool = False) -> Any:
    def clean(value: object) -> str | None:
        if not isinstance(value, str):
            return None
        text = _CONTROL.sub("", value).strip()[:max_len].strip()
        if lower:
            text = text.lower()
        return text or None

    return BeforeValidator(clean)


def _click_id(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text if 0 < len(text) <= CLICK_ID_MAX and _CLICK_ID.match(text) else None


def _landing(value: object) -> str | None:
    """A path on our own site, without query or fragment (they can carry anything)."""
    if not isinstance(value, str):
        return None
    path = value.split("?", 1)[0].split("#", 1)[0].strip()
    if not path.startswith("/") or path.startswith("//") or _CONTROL.search(path):
        return None
    return path[:LANDING_MAX]


def _when(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


Utm = Annotated[str | None, _clean(UTM_MAX)]
UtmLower = Annotated[str | None, _clean(UTM_MAX, lower=True)]
ClickId = Annotated[str | None, BeforeValidator(_click_id)]


class AttributionIn(BaseModel):
    """What the browser captured on landing. Unknown keys are ignored, never refused."""

    model_config = ConfigDict(extra="ignore")

    utm_source: UtmLower = None
    utm_medium: UtmLower = None
    utm_campaign: Utm = None
    utm_term: Utm = None
    utm_content: Utm = None
    gclid: ClickId = None
    fbclid: ClickId = None
    ttclid: ClickId = None
    landing_path: Annotated[str | None, BeforeValidator(_landing)] = None
    first_seen_at: Annotated[datetime | None, BeforeValidator(_when)] = None


class AttributionRead(BaseModel):
    """On admin order detail (A4). `source` / `medium` fall back to the click ID's network."""

    source: str
    medium: str
    campaign: str | None
    utm_term: str | None
    utm_content: str | None
    gclid: str | None
    fbclid: str | None
    ttclid: str | None
    landing_path: str | None
    first_seen_at: datetime | None
