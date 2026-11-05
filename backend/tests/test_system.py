from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import Settings, get_settings
from app.core.db import get_session
from app.main import create_app


class _Result:
    def __init__(self, value: str | None) -> None:
        self._value = value

    def first(self) -> str | None:
        return self._value


class FakeSession:
    """Stands in for AsyncSession so these tests need no database."""

    def __init__(self, ts_version: str | None = "2.31.0", fail: bool = False) -> None:
        self.ts_version = ts_version
        self.fail = fail

    async def exec(self, *_: Any, **__: Any) -> _Result:
        if self.fail:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        return _Result(self.ts_version)


def client_with(session: FakeSession) -> httpx.AsyncClient:
    app = create_app()

    async def _override() -> AsyncIterator[FakeSession]:
        yield session

    app.dependency_overrides[get_session] = _override
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_health_ok_when_timescaledb_installed() -> None:
    async with client_with(FakeSession("2.31.0")) as client:
        res = await client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {
        "status": "ok",
        "database": "up",
        "timescaledb": "2.31.0",
        "version": "0.1.0",
    }


async def test_health_degraded_without_timescaledb() -> None:
    async with client_with(FakeSession(None)) as client:
        res = await client.get("/api/v1/health")
    assert res.status_code == 503
    assert res.json()["status"] == "degraded"
    assert res.json()["database"] == "up"


async def test_health_ok_without_timescaledb_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "timescale_enabled", False)
    async with client_with(FakeSession(None)) as client:
        res = await client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.parametrize(
    "url",
    ["postgres://u:p@host/db", "postgresql://u:p@host/db", "postgresql+asyncpg://u:p@host/db"],
)
def test_database_url_uses_asyncpg(url: str) -> None:
    assert Settings(database_url=url).database_url == "postgresql+asyncpg://u:p@host/db"


async def test_health_degraded_when_database_down() -> None:
    async with client_with(FakeSession(fail=True)) as client:
        res = await client.get("/api/v1/health")
    assert res.status_code == 503
    assert res.json()["database"] == "down"


async def test_unknown_route_uses_error_shape() -> None:
    async with client_with(FakeSession()) as client:
        res = await client.get("/api/v1/nope")
    assert res.status_code == 404
    assert res.json() == {"error": {"code": "NOT_FOUND", "message": "Not Found"}}


@pytest.mark.parametrize("path", ["/api/v1/health"])
def test_operation_ids_are_readable(path: str) -> None:
    schema = create_app().openapi()
    op = schema["paths"][path]["get"]
    assert op["operationId"] == "system_health"
