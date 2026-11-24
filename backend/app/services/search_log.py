"""Storefront search log (R26, A22, D42).

The shop page posts each submitted search once; the server normalises the term,
counts matching products itself (the browser's count isn't trusted) and stores
term + count + time. Terms that look like personal data (an email, a phone or
any long number) are not stored at all, and nothing identifies the searcher.
"""

import hashlib
import re
from datetime import timedelta

from sqlalchemy import func
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.integrations.storage import ObjectStorage
from app.models.base import utcnow
from app.models.cart import RateEvent
from app.models.search import SearchEvent
from app.schemas.common import PageParams
from app.schemas.shop import ShopFilters
from app.services import shop as shop_service

TERM_MAX = 100
TERM_MIN = 2
PER_CLIENT = 30
"""Searches logged per client per WINDOW; more are dropped silently (the search still works)."""
WINDOW = timedelta(minutes=10)

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_SPACES = re.compile(r"\s+")
_EMAIL = re.compile(r"\S+@\S+")
_LONG_NUMBER = re.compile(r"\d[\d\s().+-]{6,}\d")
"""8+ digits, possibly spaced or dashed: a phone, ID or card number, never a product."""


def normalize(term: str) -> str | None:
    """Lowercase, single spaces, at most 100 chars. None for empty or personal-looking terms."""
    text = _SPACES.sub(" ", _CONTROL.sub(" ", term)).strip().lower()[:TERM_MAX].strip()
    if len(text) < TERM_MIN or _EMAIL.search(text) or _LONG_NUMBER.search(text):
        return None
    return text


async def record(
    session: AsyncSession, storage: ObjectStorage, raw: str, client: str | None
) -> bool:
    """Store one search. Returns whether a row was written."""
    term = normalize(raw)
    if term is None:
        return False
    # Rate key is a hash, so the log tables never hold an IP.
    key = "search:" + hashlib.sha256((client or "?").encode()).hexdigest()[:24]
    since = utcnow() - WINDOW
    recent = (
        await session.exec(
            select(func.count())
            .select_from(RateEvent)
            .where(RateEvent.key == key, col(RateEvent.created_at) >= since)
        )
    ).one()
    if recent >= PER_CLIENT:
        return False
    _, total = await shop_service.list_products(
        session, storage, PageParams(page=1, page_size=1), ShopFilters(q=term)
    )
    session.add(RateEvent(key=key))
    session.add(SearchEvent(term=term, result_count=total))
    await session.commit()
    return True
