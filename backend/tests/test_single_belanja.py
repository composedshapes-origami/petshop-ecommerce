"""D48: one shop page, /belanja. The seeded menus match migration 0028."""

from typing import Any

import httpx
from sqlmodel.ext.asyncio.session import AsyncSession

from tests.factories import seed_rbac


async def test_header_has_one_belanja_link(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await seed_rbac(session)
    nodes = (await client.get("/api/v1/menus/header")).json()["nodes"]
    belanja = [n for n in nodes if n["text"] == "Belanja"]
    assert len(belanja) == 1
    assert belanja[0]["url"] == "/belanja"
    assert not belanja[0]["children"]
    urls = {n["url"] for n in nodes}
    assert not {"/shop", "/anjing", "/kucing"} & urls


async def test_footer_pet_links_are_shop_filters(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await seed_rbac(session)
    nodes: list[dict[str, Any]] = (await client.get("/api/v1/menus/footer")).json()["nodes"]
    children: list[dict[str, Any]] = []
    for n in nodes:
        children += n["children"] or []
    urls = {c["url"] for c in children}
    assert {"/belanja?jenis=dog", "/belanja?jenis=cat"} <= urls
    assert not {"/anjing", "/kucing"} & urls
