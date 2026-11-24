"""Storefront search log and the "Kata kunci populer" report (R26, A22, D42)."""

import datetime as dt

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.search import SearchEvent
from app.services import search_log
from tests.factories import bearer, customer, product, staff, superadmin

API = "/api/v1/admin"
ORIGIN = {"Origin": "http://localhost:3000"}


def test_normalize_drops_personal_data() -> None:
    assert search_log.normalize("  Snack   KUCING\t ") == "snack kucing"
    assert search_log.normalize("x" * 300) == "x" * 100
    assert search_log.normalize("a") is None
    assert search_log.normalize("budi@example.com") is None
    assert search_log.normalize("0812-3456-7890") is None
    assert search_log.normalize("+62 812 3456 7890") is None
    assert search_log.normalize("royal canin 2 kg") == "royal canin 2 kg"


async def _log(client: httpx.AsyncClient, term: str) -> httpx.Response:
    return await client.post("/api/v1/catalog/search-log", json={"term": term}, headers=ORIGIN)


@pytest.mark.db
async def test_search_log_stores_term_and_server_count_only(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await product(session, name="Biskuit Ayam", variants=[("BA-1", 10_000, 5)])
    assert (await _log(client, " Biskuit ")).status_code == 204
    assert (await _log(client, "kangguru")).status_code == 204
    assert (await _log(client, "budi@example.com")).status_code == 204  # accepted, not stored
    rows = (await session.exec(select(SearchEvent).order_by(col(SearchEvent.created_at)))).all()
    assert [(r.term, r.result_count) for r in rows] == [("biskuit", 1), ("kangguru", 0)]
    # Cross-site POSTs are refused like every other state-changing request (D30).
    bad = await client.post(
        "/api/v1/catalog/search-log",
        json={"term": "x"},
        headers={"Origin": "https://evil.example"},
    )
    assert bad.status_code == 403


@pytest.mark.db
async def test_search_log_is_capped_per_client(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    for n in range(search_log.PER_CLIENT + 5):
        await _log(client, f"kata {n}")
    count = len((await session.exec(select(SearchEvent))).all())
    assert count == search_log.PER_CLIENT


@pytest.mark.db
async def test_search_terms_report(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    at = dt.datetime(2026, 11, 3, 3, 0, tzinfo=dt.UTC)
    rows = [
        ("snack kucing", 4, at),
        ("snack kucing", 4, at + dt.timedelta(hours=1)),
        ("snack kucing", 5, at + dt.timedelta(hours=2)),
        ("pasir wangi", 0, at),
        ("pasir wangi", 0, at + dt.timedelta(hours=1)),
        ("kalung gps", 0, at),
        ("kalung gps", 2, at + dt.timedelta(hours=3)),  # added since: off the zero list
        ("royal canin", 3, dt.datetime(2026, 11, 20, 3, 0, tzinfo=dt.UTC)),  # out of range
    ]
    session.add_all(SearchEvent(term=t, result_count=c, created_at=w) for t, c, w in rows)
    await session.commit()

    r = await client.get(
        f"{API}/reports/search-terms?date_from=2026-11-01&date_to=2026-11-10", headers=bearer(owner)
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total_searches"] == 7 and body["zero_result_searches"] == 3
    assert [(x["term"], x["searches"], x["last_result_count"]) for x in body["top"]] == [
        ("snack kucing", 3, 5),
        ("kalung gps", 2, 2),
        ("pasir wangi", 2, 0),
    ]
    assert [x["term"] for x in body["zero_results"]] == ["pasir wangi"]


@pytest.mark.db
async def test_search_terms_report_needs_the_reports_permission(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    url = f"{API}/reports/search-terms?date_from=2026-11-01&date_to=2026-11-10"
    gudang = await staff(session, {"inventory": ["list"]})
    assert (await client.get(url, headers=bearer(gudang))).status_code == 403
    finance = await staff(session, {"reports": ["list"]}, email="finance@toko.id")
    assert (await client.get(url, headers=bearer(finance))).status_code == 200
    buyer = await customer(session, "iseng@example.com")
    assert (await client.get(url, headers=bearer(buyer, "shop"))).status_code == 404
