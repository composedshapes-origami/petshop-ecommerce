"""Wishlist (P16, R7)."""

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class WishlistRead(BaseModel):
    product_ids: list[uuid.UUID]
    """Newest first. Only products that are still on sale."""


class WishlistMerge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_ids: Annotated[list[uuid.UUID], Field(max_length=200)]


class ProductIds(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: Annotated[list[uuid.UUID], Field(max_length=60)]
