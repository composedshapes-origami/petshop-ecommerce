"""Shared fixtures.

DB tests (marked `db`) use TEST_DATABASE_URL and are skipped when it can't be
reached. Tables are created from the SQLModel metadata and truncated per test.
TimescaleDB isn't needed for them; CI also runs the real Alembic migrations on
the TimescaleDB image.
"""

import os
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

import app.models  # noqa: F401  # pyright: ignore[reportUnusedImport]  (registers tables)
from app.core.db import get_session
from app.integrations.email import RecordingEmailSender, get_email_sender
from app.main import create_app

FRONTEND_ORIGIN = "http://localhost:3000"  # the default CORS_ORIGINS entry

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://petshop@127.0.0.1:55432/petshop_test"
)


@pytest.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(TEST_DATABASE_URL)
    try:
        async with eng.begin() as conn:
            await conn.run_sync(SQLModel.metadata.drop_all)
            await conn.run_sync(SQLModel.metadata.create_all)
    except OSError as exc:
        await eng.dispose()
        pytest.skip(f"test database unavailable at {TEST_DATABASE_URL}: {exc}")
    yield eng
    await eng.dispose()


@pytest.fixture
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    tables = ", ".join(t.name for t in SQLModel.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture
async def session(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with session_factory() as s:
        yield s


@pytest.fixture
def mailbox() -> RecordingEmailSender:
    return RecordingEmailSender()


@pytest.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession], mailbox: RecordingEmailSender
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_email_sender] = lambda: mailbox
    transport = httpx.ASGITransport(app=app)
    # Browsers send Origin on every write; the Origin check (D30) requires it.
    async with httpx.AsyncClient(
        transport=transport, base_url="http://localhost", headers={"Origin": FRONTEND_ORIGIN}
    ) as c:
        yield c
