"""First-party ad attribution on orders (R26, D42).

`columns()` turns what checkout sent into the order's attribution columns, and
`source_of()` / `medium_of()` name the channel the same way in the order
detail and in the report: the UTM tag when there is one, else the network
whose click ID came along (gclid → google / cpc), else (direct) / (none).
"""

from datetime import datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlmodel import col

from app.models.orders import Order
from app.schemas.attribution import AttributionIn, AttributionRead

WINDOW = timedelta(days=30)
"""First touch older than this doesn't count (the browser drops it too)."""
CLOCK_SKEW = timedelta(minutes=10)
DIRECT = "(direct)"
NONE = "(none)"

# Click ID → (source, medium), in priority order, when the link had no UTM tags.
CLICK_NETWORKS: tuple[tuple[str, str, str], ...] = (
    ("gclid", "google", "cpc"),
    ("fbclid", "facebook", "paid_social"),
    ("ttclid", "tiktok", "paid_social"),
)
FIELDS = (
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
    "ttclid",
    "landing_path",
)


def columns(att: AttributionIn | None, now: datetime) -> dict[str, Any]:
    """Order column values. Empty when nothing was captured or the first touch is stale."""
    if att is None:
        return {}
    seen = att.first_seen_at
    if seen is not None:
        if seen.tzinfo is None or seen > now + CLOCK_SKEW or seen < now - WINDOW:
            return {}
    values = {f: getattr(att, f) for f in FIELDS}
    if not any(values[f] for f in FIELDS if f != "landing_path"):
        return {}
    return {**values, "attributed_at": seen or now}


def source_of(o: Order) -> str:
    if o.utm_source:
        return o.utm_source
    for field, source, _ in CLICK_NETWORKS:
        if getattr(o, field):
            return source
    return DIRECT


def medium_of(o: Order) -> str:
    if o.utm_medium:
        return o.utm_medium
    for field, _, medium in CLICK_NETWORKS:
        if getattr(o, field):
            return medium
    return NONE


def read(o: Order) -> AttributionRead | None:
    if not any(getattr(o, f) for f in FIELDS):
        return None
    return AttributionRead(
        source=source_of(o),
        medium=medium_of(o),
        campaign=o.utm_campaign,
        utm_term=o.utm_term,
        utm_content=o.utm_content,
        gclid=o.gclid,
        fbclid=o.fbclid,
        ttclid=o.ttclid,
        landing_path=o.landing_path,
        first_seen_at=o.attributed_at,
    )


def source_expr() -> sa.ColumnElement[str]:
    """SQL twin of `source_of()`, for GROUP BY in the report."""
    return sa.func.coalesce(
        col(Order.utm_source),
        sa.case(
            *((col(getattr(Order, f)).is_not(None), sa.literal(s)) for f, s, _ in CLICK_NETWORKS),
            else_=sa.literal(DIRECT),
        ),
    )


def medium_expr() -> sa.ColumnElement[str]:
    """SQL twin of `medium_of()`."""
    return sa.func.coalesce(
        col(Order.utm_medium),
        sa.case(
            *((col(getattr(Order, f)).is_not(None), sa.literal(m)) for f, _, m in CLICK_NETWORKS),
            else_=sa.literal(NONE),
        ),
    )
