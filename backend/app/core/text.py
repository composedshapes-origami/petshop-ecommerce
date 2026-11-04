"""Rich-text sanitising and slugs (D30)."""

import re
import unicodedata
from typing import Annotated

import nh3
from pydantic import AfterValidator, Field

_TAGS = {
    "p",
    "br",
    "h2",
    "h3",
    "h4",
    "ul",
    "ol",
    "li",
    "a",
    "strong",
    "em",
    "b",
    "i",
    "u",
    "img",
    "blockquote",
    "hr",
}
_ATTRS = {"a": {"href", "title"}, "img": {"src", "alt", "width", "height"}}
_URL_SCHEMES = {"https", "http", "mailto", "tel"}


def sanitize_html(html: str) -> str:
    """Allow-listed tags and attributes only. No script, style, iframe, on* or style=."""
    return nh3.clean(
        html,
        tags=_TAGS,
        attributes=_ATTRS,
        url_schemes=_URL_SCHEMES,
        link_rel="noopener noreferrer nofollow",
    ).strip()


RichText = Annotated[str, Field(max_length=50_000), AfterValidator(sanitize_html)]

_SLUG = re.compile(r"[^a-z0-9]+")
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
Slug = Annotated[str, Field(min_length=1, max_length=120, pattern=SLUG_PATTERN)]


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return _SLUG.sub("-", ascii_text.lower()).strip("-")[:120] or "item"


def like_pattern(q: str) -> str:
    """`%term%` for ILIKE with `\\`, `%` and `_` escaped; use with escape="\\" (D30)."""
    term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{term}%"
