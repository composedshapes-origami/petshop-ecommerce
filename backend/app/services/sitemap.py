"""What goes in /sitemap.xml (M1): every public page a search engine should index.

Products use the shop's own visibility rule (`shop._visible_products`, D29), and
blog posts the public "published and due" rule, so nothing hidden is listed.
The frontend turns these paths into absolute URLs on its own origin.
"""

from datetime import datetime

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import fetch_rows
from app.models.base import utcnow
from app.models.content import BlogPost
from app.schemas.content import SitemapEntry
from app.services import shop as shop_service

MAX_ENTRIES = 50_000
"""The sitemap protocol's limit per file."""

STATIC_PATHS = (
    "/",
    "/shop",
    "/anjing",
    "/kucing",
    "/blog",
    "/faq",
    "/tentang-kami",
    "/kebijakan-pengiriman",
    "/kontak",
)
"""Public pages with fixed URLs. Cart, checkout, login, account and admin are left out."""


async def entries(session: AsyncSession) -> list[SitemapEntry]:
    out = [SitemapEntry(path=p, lastmod=None) for p in STATIC_PATHS]
    pt = shop_service._pt  # pyright: ignore[reportPrivateUsage]
    visible = shop_service._visible_products(shop_service._aggregate())  # pyright: ignore[reportPrivateUsage]
    products = await fetch_rows(
        session,
        visible.with_only_columns(pt.c.slug, pt.c.updated_at)
        .order_by(pt.c.updated_at.desc())
        .limit(MAX_ENTRIES),
    )
    for row in products:
        m = row._mapping  # pyright: ignore[reportPrivateUsage]
        out.append(SitemapEntry(path=f"/produk/{m['slug']}", lastmod=m["updated_at"]))
    posts = (
        await session.exec(
            select(BlogPost.slug, BlogPost.published_at, BlogPost.updated_at)
            .where(
                col(BlogPost.deleted_at).is_(None),
                BlogPost.status == "published",
                col(BlogPost.published_at) <= utcnow(),
            )
            .order_by(col(BlogPost.published_at).desc())
            .limit(MAX_ENTRIES)
        )
    ).all()
    for slug, published, updated in posts:
        last: datetime | None = max(d for d in (published, updated) if d is not None)
        out.append(SitemapEntry(path=f"/blog/{slug}", lastmod=last))
    return out[:MAX_ENTRIES]
