"""Shared schema pieces: pagination, URL rules."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class PageParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


_SAFE_SCHEMES = ("https://", "http://", "mailto:", "tel:")


def _safe_url(value: str) -> str:
    """D30: admin-entered links must be relative paths or http(s)/mailto/tel."""
    v = value.strip()
    if v.startswith("/") and not v.startswith("//"):
        return v
    if v.lower().startswith(_SAFE_SCHEMES) and "\n" not in v and " " not in v:
        return v
    raise ValueError("link must be a /path, https://, http://, mailto: or tel:")


SafeUrl = Annotated[str, Field(max_length=300), AfterValidator(_safe_url)]
