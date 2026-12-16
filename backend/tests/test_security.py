"""D30: exact CORS origins, production URL rules, and the Origin check."""

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from tests.conftest import FRONTEND_ORIGIN

STRONG = "x" * 40
SHOP = "https://toko.id"


def prod(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "production",
        "superadmin_email": "owner@toko.id",
        "jwt_secret": STRONG,
        "auth_code_secret": STRONG,
        "proxy_secret": STRONG,
        "app_url": SHOP,
        "cors_origins": [SHOP],
    }
    values.update(overrides)
    return Settings(**values)  # pyright: ignore[reportArgumentType]


# --- Settings ---------------------------------------------------------------


@pytest.mark.parametrize(
    "origin",
    ["*", "https://*.toko.id", "https://toko.id/shop", "toko.id", "ftp://toko.id", ""],
)
def test_rejects_inexact_origins_everywhere(origin: str) -> None:
    with pytest.raises(ValidationError, match="CORS_ORIGINS must be exact origins"):
        Settings(app_env="development", cors_origins=[origin])  # pyright: ignore[reportCallIssue]


def test_normalises_origins() -> None:
    s = Settings(app_env="development", cors_origins=[" HTTPS://Toko.ID/ "])  # pyright: ignore[reportCallIssue]
    assert s.cors_origins == ["https://toko.id"]


def test_dev_allows_localhost() -> None:
    s = Settings(app_env="development", cors_origins=["http://localhost:3000"])  # pyright: ignore[reportCallIssue]
    assert s.cors_origins == ["http://localhost:3000"]


def test_production_accepts_https_origins() -> None:
    assert prod(cors_origins=[SHOP, "https://www.toko.id"]).cors_origins == [
        SHOP,
        "https://www.toko.id",
    ]


@pytest.mark.parametrize(
    ("origins", "message"),
    [
        (["http://toko.id"], "must be https://"),
        (["https://localhost:3000"], "must not be local"),
        (["https://127.0.0.1"], "must not be local"),
        (["https://petshop.localhost"], "must not be local"),
        ([], "CORS_ORIGINS is empty"),
    ],
)
def test_production_rejects_unsafe_origins(origins: list[str], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        prod(cors_origins=origins)


@pytest.mark.parametrize("url", ["http://toko.id", "https://localhost:3000"])
def test_production_needs_public_https_app_url(url: str) -> None:
    with pytest.raises(ValidationError, match="APP_URL must be a public https://"):
        prod(app_url=url)


def test_production_reports_every_problem_at_once() -> None:
    with pytest.raises(ValidationError) as exc:
        prod(jwt_secret="short", cors_origins=["http://toko.id"])
    text = str(exc.value)
    assert "JWT_SECRET" in text
    assert "must be https://" in text


# --- Origin check + CORS (no database needed) -------------------------------


@pytest.fixture
async def api() -> httpx.AsyncClient:
    from app.main import create_app

    transport = httpx.ASGITransport(app=create_app())
    return httpx.AsyncClient(transport=transport, base_url="http://localhost")


async def test_write_without_origin_is_refused(api: httpx.AsyncClient) -> None:
    r = await api.post("/api/v1/auth/logout")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "BAD_ORIGIN"


async def test_write_from_another_site_is_refused(api: httpx.AsyncClient) -> None:
    r = await api.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert r.json()["error"] == {
        "code": "BAD_ORIGIN",
        "message": "This request must come from the shop's own website.",
        "details": {"origin": "https://evil.example"},
    }
    assert "access-control-allow-origin" not in r.headers


@pytest.mark.parametrize("origin", ["null", "http://localhost:3000.evil.example"])
async def test_lookalike_origins_are_refused(api: httpx.AsyncClient, origin: str) -> None:
    r = await api.post("/api/v1/auth/logout", headers={"Origin": origin})
    assert r.status_code == 403


async def test_write_from_our_frontend_passes(api: httpx.AsyncClient) -> None:
    # No refresh cookie, so logout is a no-op 204, but it got past the Origin check.
    r = await api.post("/api/v1/auth/logout", headers={"Origin": FRONTEND_ORIGIN})
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == FRONTEND_ORIGIN
    assert r.headers["access-control-allow-credentials"] == "true"


async def test_reads_do_not_need_origin(api: httpx.AsyncClient) -> None:
    r = await api.get("/api/openapi.json")
    assert r.status_code == 200


async def test_preflight_from_our_frontend(api: httpx.AsyncClient) -> None:
    r = await api.options(
        "/api/v1/auth/code",
        headers={
            "Origin": FRONTEND_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == FRONTEND_ORIGIN
    assert r.headers["access-control-max-age"] == "600"


async def test_preflight_from_another_site_gets_no_cors(api: httpx.AsyncClient) -> None:
    r = await api.options(
        "/api/v1/auth/code",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers


async def test_preflight_refuses_unlisted_headers(api: httpx.AsyncClient) -> None:
    r = await api.options(
        "/api/v1/auth/code",
        headers={
            "Origin": FRONTEND_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-evil",
        },
    )
    assert r.status_code == 400


def test_refused_settings_dont_echo_values() -> None:
    """A refused production config logs the reason, never the other values (keys included)."""
    with pytest.raises(ValidationError) as caught:
        prod(payment_gateway="fake", midtrans_server_key="SB-Mid-server-rahasia")
    message = str(caught.value)
    assert "can't be fake in production" in message
    assert "SB-Mid-server-rahasia" not in message
    assert STRONG not in message
