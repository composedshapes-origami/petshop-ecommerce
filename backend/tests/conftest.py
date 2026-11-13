"""Shared fixtures.

DB tests (marked `db`) use TEST_DATABASE_URL and are skipped when it can't be
reached. Tables are created from the SQLModel metadata and truncated per test.
TimescaleDB isn't needed for them; CI also runs the real Alembic migrations on
the TimescaleDB image.
"""

import importlib.util
import os
from collections.abc import AsyncIterator
from pathlib import Path
from types import ModuleType

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

import app.models  # noqa: F401  # pyright: ignore[reportUnusedImport]  (registers tables)
from app.core.db import get_session, get_session_factory
from app.integrations.email import RecordingEmailSender, get_email_sender
from app.integrations.midtrans import get_payment_gateway
from app.integrations.midtrans.fake import FakePaymentGateway
from app.integrations.shipping import get_shipping_provider
from app.integrations.shipping.fake import FakeShippingProvider
from app.integrations.storage import MemoryStorage, get_storage
from app.main import create_app

FRONTEND_ORIGIN = "http://localhost:3000"  # the default CORS_ORIGINS entry


def _migration(filename: str) -> ModuleType:
    path = Path(__file__).parents[1] / "alembic" / "versions" / filename
    spec = importlib.util.spec_from_file_location(filename.removesuffix(".py"), path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://petshop@127.0.0.1:55432/petshop_test"
)


@pytest.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(TEST_DATABASE_URL)
    try:
        async with eng.begin() as conn:
            for view in ("sales_by_variant_daily", "sales_daily"):
                await conn.execute(text(f"DROP VIEW IF EXISTS {view}"))
            await conn.run_sync(SQLModel.metadata.drop_all)
            await conn.run_sync(SQLModel.metadata.create_all)
            # Report views, exactly as migration 0008 creates them without TimescaleDB.
            for sql in _migration("20261104_0008_sales_aggregates.py").plain_statements():
                await conn.execute(text(sql))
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
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def shipping() -> FakeShippingProvider:
    return FakeShippingProvider()


@pytest.fixture
def gateway() -> FakePaymentGateway:
    return FakePaymentGateway()


@pytest.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession],
    mailbox: RecordingEmailSender,
    storage: MemoryStorage,
    shipping: FakeShippingProvider,
    gateway: FakePaymentGateway,
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_email_sender] = lambda: mailbox
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_shipping_provider] = lambda: shipping
    app.dependency_overrides[get_payment_gateway] = lambda: gateway
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    transport = httpx.ASGITransport(app=app)
    # Browsers send Origin on every write; the Origin check (D30) requires it.
    async with httpx.AsyncClient(
        transport=transport, base_url="http://localhost", headers={"Origin": FRONTEND_ORIGIN}
    ) as c:
        yield c
