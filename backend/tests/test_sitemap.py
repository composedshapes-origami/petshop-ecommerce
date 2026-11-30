"""Sitemap entries (M1): only what the public shop and blog show."""

import datetime as dt

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.base import utcnow
from app.models.content import BlogPost
from app.services.sitemap import STATIC_PATHS
from tests.factories import product

pytestmark = pytest.mark.db


async def test_sitemap_lists_only_public_pages(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    live, _ = await product(session, name="Biskuit Ayam")
    hidden, _ = await product(session, name="Rahasia")
    hidden.is_active = False
    gone, _ = await product(session, name="Dihapus")
    gone.deleted_at = utcnow()
    now = utcnow()
    session.add_all(
        [
            BlogPost(title="Tips", slug="tips-kucing", status="published", published_at=now),
            BlogPost(title="Draf", slug="draf", status="draft"),
            BlogPost(
                title="Nanti",
                slug="terjadwal",
                status="published",
                published_at=now + dt.timedelta(days=1),
            ),
            BlogPost(
                title="Hapus",
                slug="terhapus",
                status="published",
                published_at=now,
                deleted_at=now,
            ),
            hidden,
            gone,
        ]
    )
    await session.commit()

    r = await client.get("/api/v1/content/sitemap")
    assert r.status_code == 200, r.text
    assert "s-maxage" in r.headers["cache-control"]
    paths = [e["path"] for e in r.json()]
    assert paths[: len(STATIC_PATHS)] == list(STATIC_PATHS)
    assert f"/produk/{live.slug}" in paths
    assert "/blog/tips-kucing" in paths
    assert "/belanja" in paths  # D48: one shop page; the old URLs 301 there
    assert not {"/shop", "/anjing", "/kucing"} & set(paths)
    for path in (
        f"/produk/{hidden.slug}",
        f"/produk/{gone.slug}",
        "/blog/draf",
        "/blog/terjadwal",
        "/blog/terhapus",
    ):
        assert path not in paths
    assert not any(
        p.startswith(("/admin", "/akun", "/checkout", "/keranjang", "/masuk")) for p in paths
    )
    entry = next(e for e in r.json() if e["path"] == f"/produk/{live.slug}")
    assert entry["lastmod"] is not None
