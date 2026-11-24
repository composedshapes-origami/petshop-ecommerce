"""SUPERADMIN from .env (R21, D22)."""

import logging
import re

import httpx
import pytest
from pydantic import ValidationError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.bootstrap import ensure_superadmin
from app.core.config import Settings
from app.integrations.email import RecordingEmailSender
from app.models.auth import SUPERADMIN_ROLE, Role, User, UserRole

pytestmark = pytest.mark.db


def settings(email: str | None) -> Settings:
    return Settings(app_env="test", superadmin_email=email)  # pyright: ignore[reportCallIssue]


async def superadmin_emails(session: AsyncSession) -> list[str]:
    rows = await session.exec(
        select(User.email)
        .join(UserRole, col(UserRole.user_id) == col(User.id))
        .join(Role, col(Role.id) == col(UserRole.role_id))
        .where(Role.name == SUPERADMIN_ROLE)
        .order_by(User.email)
    )
    return list(rows.all())


async def test_creates_the_superadmin(session: AsyncSession) -> None:
    user = await ensure_superadmin(session, settings("owner@toko.id"))
    assert user is not None
    assert await superadmin_emails(session) == ["owner@toko.id"]
    role = (await session.exec(select(Role).where(Role.name == SUPERADMIN_ROLE))).one()
    assert role.is_system is True


async def test_is_idempotent(session: AsyncSession) -> None:
    for _ in range(3):
        await ensure_superadmin(session, settings("owner@toko.id"))
    assert len((await session.exec(select(User))).all()) == 1
    assert len((await session.exec(select(Role))).all()) == 1
    assert len((await session.exec(select(UserRole))).all()) == 1


async def test_normalises_the_email(session: AsyncSession) -> None:
    await ensure_superadmin(session, settings("  Owner@Toko.ID "))
    assert await superadmin_emails(session) == ["owner@toko.id"]


async def test_promotes_an_existing_customer(session: AsyncSession) -> None:
    session.add(User(email="owner@toko.id"))
    await session.commit()
    await ensure_superadmin(session, settings("owner@toko.id"))
    assert await superadmin_emails(session) == ["owner@toko.id"]
    assert len((await session.exec(select(User))).all()) == 1


async def test_changing_the_email_only_grants(
    session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    await ensure_superadmin(session, settings("old@toko.id"))
    with caplog.at_level(logging.WARNING, logger="bootstrap"):
        await ensure_superadmin(session, settings("new@toko.id"))
    assert await superadmin_emails(session) == ["new@toko.id", "old@toko.id"]
    assert "old@toko.id" in caplog.text


async def test_missing_email_warns_outside_production(
    session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="bootstrap"):
        assert await ensure_superadmin(session, settings(None)) is None
    assert "SUPERADMIN_EMAIL is not set" in caplog.text
    assert (await session.exec(select(User))).all() == []


def test_production_refuses_to_start_without_it() -> None:
    strong = "x" * 40
    with pytest.raises(ValidationError, match="SUPERADMIN_EMAIL"):
        Settings(app_env="production", jwt_secret=strong, auth_code_secret=strong)  # pyright: ignore[reportCallIssue]


def test_production_rejects_dev_secrets() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET, AUTH_CODE_SECRET"):
        Settings(app_env="production", superadmin_email="owner@toko.id")  # pyright: ignore[reportCallIssue]


def test_production_accepts_full_config() -> None:
    strong = "x" * 40
    s = Settings(  # pyright: ignore[reportCallIssue]
        app_env="production",
        superadmin_email="owner@toko.id",
        jwt_secret=strong,
        auth_code_secret=strong,
        proxy_secret=strong,
        app_url="https://toko.id",
        cors_origins=["https://toko.id"],
    )
    assert s.is_production


async def test_superadmin_logs_in_with_a_code_like_everyone_else(
    session: AsyncSession, client: httpx.AsyncClient, mailbox: RecordingEmailSender
) -> None:
    await ensure_superadmin(session, settings("owner@toko.id"))
    assert (
        await client.post("/api/v1/auth/code", json={"email": "owner@toko.id"})
    ).status_code == 202
    match = re.search(r"\b(\d{6})\b", mailbox.sent[-1].text)
    assert match
    res = await client.post(
        "/api/v1/auth/verify", json={"email": "owner@toko.id", "code": match.group(1)}
    )
    assert res.status_code == 200
    assert res.json()["user"]["is_superadmin"] is True
    assert res.json()["user"]["roles"] == [SUPERADMIN_ROLE]
