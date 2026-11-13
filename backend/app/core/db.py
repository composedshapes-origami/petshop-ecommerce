from collections.abc import AsyncIterator, Sequence
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import Executable, Row
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings

_settings = get_settings()

engine: AsyncEngine = create_async_engine(
    _settings.database_url,
    echo=_settings.db_echo,
    pool_pre_ping=True,
)

SessionFactory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request. Services own commit/rollback (coding_style.md)."""
    async with SessionFactory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """For work after the response (background tasks), which needs its own session."""
    return SessionFactory


SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]


async def fetch_rows(session: AsyncSession, stmt: Executable) -> Sequence[Row[Any]]:
    """Run a multi-column SQLAlchemy Core select (lists with aggregates, reports).

    SQLModel's typed `select()` only overloads a few columns; wide queries are
    built with `sqlalchemy.select` and run here. Always bound parameters (D30).
    """
    conn = await session.connection()  # same transaction as the ORM work
    return (await conn.execute(stmt)).all()


async def fetch_scalar(session: AsyncSession, stmt: Executable) -> Any:
    conn = await session.connection()
    return (await conn.execute(stmt)).scalar()
