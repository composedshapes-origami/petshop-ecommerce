"""Store branding schemas (A17, D31).

`BrandData` is the whole brand. It's stored as JSONB, so a new field needs a
default here (old rows stay valid) but no migration.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.content import MediaRead

# Colours end up inside a <style> tag, so only #rrggbb is accepted (D30, D31).
HexColor = Annotated[
    str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$", to_lower=True, strip_whitespace=True)
]

# Self-hosted fonts (frontend/app/lib/brandFonts.ts). Keep the two lists identical.
FontKey = Literal[
    "fredoka", "jost", "nunito", "quicksand", "poppins", "baloo-2", "plus-jakarta-sans", "inter"
]
Radius = Literal["small", "medium", "large"]
BrandStatus = Literal["draft", "published", "archived"]


class BrandColors(BaseModel):
    """One value per theme token in theme.css (`--color-navy-950` → `navy_950`)."""

    model_config = ConfigDict(extra="forbid")

    navy_950: HexColor = "#061f33"
    navy_900: HexColor = "#0a2e4a"
    navy_700: HexColor = "#1d4a6e"
    sun_400: HexColor = "#ffd100"
    sun_500: HexColor = "#f2c200"
    aqua_100: HexColor = "#d4f5f7"
    aqua_300: HexColor = "#9be6ee"
    card: HexColor = "#eef5fd"
    lavender: HexColor = "#ede3fb"
    sage: HexColor = "#e5eed3"
    ink: HexColor = "#0a2e4a"
    muted: HexColor = "#4b6378"


class BrandData(BaseModel):
    """The editable brand. Defaults match theme.css and seed the first version."""

    model_config = ConfigDict(extra="forbid")

    store_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)
    ] = "Petshop"
    tagline: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = (
        "Camilan dan perlengkapan terbaik untuk anjing dan kucing Anda."
    )
    legal_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    colors: BrandColors = Field(default_factory=BrandColors)
    font_display: FontKey = "fredoka"
    font_body: FontKey = "jost"
    radius: Radius = "medium"
    logo: uuid.UUID | None = None
    """Media ID (purpose `brand`) for light backgrounds: the header."""
    logo_inverse: uuid.UUID | None = None
    """Media ID (purpose `brand`) for the dark footer."""
    # Favicon and share image come later: they need their own sizes.


class ContrastCheck(BaseModel):
    """One WCAG 2.2 AA text-contrast pair (N3)."""

    key: str
    """Stable id, e.g. "white_on_navy_900"."""
    foreground: str
    background: str
    ratio: float
    minimum: float
    passes: bool


class BrandVersionRead(BaseModel):
    id: uuid.UUID
    status: BrandStatus
    data: BrandData
    logo: MediaRead | None = None
    logo_inverse: MediaRead | None = None
    contrast: list[ContrastCheck]
    created_at: datetime
    created_by_email: str | None = None
    published_at: datetime | None = None
    published_by_email: str | None = None


class BrandPublicRead(BaseModel):
    """What the storefront needs. `version` changes on every publish (ETag, favicon ?v=)."""

    version: uuid.UUID
    data: BrandData
    logo: MediaRead | None = None
    logo_inverse: MediaRead | None = None


class BrandAdminRead(BaseModel):
    published: BrandVersionRead
    draft: BrandVersionRead | None
    defaults: BrandData
