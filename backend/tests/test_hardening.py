"""D39: client IP behind proxies, security headers, body caps and rate limits."""

import httpx
import pytest
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp

from app.core.config import Settings
from app.core.headers import SecurityHeadersMiddleware
from app.core.limits import GLOBAL, RULES, BodyLimitMiddleware, RateLimiter, RateLimitMiddleware
from app.core.proxy import ProxyMiddleware
from tests.conftest import FRONTEND_ORIGIN
from tests.test_security import STRONG, prod

SECRET = "s" * 40


def settings(**values: object) -> Settings:
    return Settings(app_env="development", **values)  # pyright: ignore[reportArgumentType]


async def _echo(request: Request) -> JSONResponse:
    body = await request.body()
    return JSONResponse(
        {
            "ip": request.client.host if request.client else None,
            "url": str(request.url),
            "internal": bool(request.scope.get("state", {}).get("internal")),
            "size": len(body),
        }
    )


def echo_app() -> Starlette:
    return Starlette(routes=[Route("/{path:path}", _echo, methods=["GET", "POST"])])


def client_for(app: ASGIApp) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("10.0.0.9", 1234)),
        base_url="http://shop.test",
    )


# --- Client IP and scheme ---------------------------------------------------


async def test_peer_mode_ignores_forwarded_headers() -> None:
    app = ProxyMiddleware(echo_app(), settings=settings())
    async with client_for(app) as c:
        r = await c.get("/x", headers={"X-Forwarded-For": "1.2.3.4", "True-Client-IP": "5.6.7.8"})
    assert r.json()["ip"] == "10.0.0.9"
    assert r.json()["url"].startswith("http://")


@pytest.mark.parametrize(
    ("xff", "hops", "expected"),
    [
        ("6.6.6.6, 203.0.113.7", 1, "203.0.113.7"),  # client-written entry ignored
        ("6.6.6.6, 203.0.113.7, 10.1.1.1", 2, "203.0.113.7"),
        ("203.0.113.7", 2, "10.0.0.9"),  # fewer entries than hops: keep the peer
        ("not-an-ip", 1, "10.0.0.9"),
    ],
)
async def test_x_forwarded_for_counts_from_the_right(xff: str, hops: int, expected: str) -> None:
    s = settings(client_ip_source="x-forwarded-for", trusted_proxy_hops=hops)
    async with client_for(ProxyMiddleware(echo_app(), settings=s)) as c:
        r = await c.get("/x", headers={"X-Forwarded-For": xff, "X-Forwarded-Proto": "https"})
    assert r.json()["ip"] == expected
    assert r.json()["url"].startswith("https://")


async def test_true_client_ip() -> None:
    s = settings(client_ip_source="true-client-ip")
    async with client_for(ProxyMiddleware(echo_app(), settings=s)) as c:
        r = await c.get(
            "/x", headers={"True-Client-IP": "2001:db8::1", "X-Forwarded-For": "6.6.6.6"}
        )
    assert r.json()["ip"] == "2001:db8::1"


async def test_proxy_secret_unlocks_client_ip_header() -> None:
    s = settings(client_ip_source="true-client-ip", proxy_secret=SECRET)
    async with client_for(ProxyMiddleware(echo_app(), settings=s)) as c:
        good = await c.get(
            "/x",
            headers={
                "True-Client-IP": "198.51.100.2",  # the frontend, as Cloudflare saw it
                "X-Petshop-Proxy-Secret": SECRET,
                "X-Petshop-Client-IP": "203.0.113.7",
            },
        )
        forged = await c.get(
            "/x",
            headers={
                "True-Client-IP": "198.51.100.9",
                "X-Petshop-Proxy-Secret": "wrong" * 8,
                "X-Petshop-Client-IP": "6.6.6.6",
            },
        )
        ssr = await c.get("/x", headers={"X-Petshop-Proxy-Secret": SECRET})
    assert good.json() == {**good.json(), "ip": "203.0.113.7", "internal": False}
    assert forged.json()["ip"] == "198.51.100.9"
    assert forged.json()["internal"] is False
    assert ssr.json()["internal"] is True


async def test_production_redirects_plain_http_but_not_health() -> None:
    s = prod(client_ip_source="x-forwarded-for")
    async with client_for(ProxyMiddleware(echo_app(), settings=s)) as c:
        r = await c.get("/api/v1/catalog/products?q=a", headers={"X-Forwarded-Proto": "http"})
        health = await c.get("/api/v1/health", headers={"X-Forwarded-Proto": "http"})
        https = await c.get("/api/v1/catalog/products", headers={"X-Forwarded-Proto": "https"})
    assert r.status_code == 308
    assert r.headers["location"] == "https://shop.test/api/v1/catalog/products?q=a"
    assert health.status_code == 200
    assert https.status_code == 200


# --- Settings ---------------------------------------------------------------


def test_production_needs_a_long_proxy_secret() -> None:
    with pytest.raises(ValidationError, match="PROXY_SECRET"):
        prod(proxy_secret=None)
    with pytest.raises(ValidationError, match="PROXY_SECRET"):
        prod(proxy_secret="short")
    assert prod(proxy_secret=STRONG).proxy_secret == STRONG


def test_production_rejects_a_short_jobs_secret_but_allows_none() -> None:
    assert prod(jobs_secret="").jobs_secret == ""
    with pytest.raises(ValidationError, match="JOBS_SECRET"):
        prod(jobs_secret="short")


def test_production_keeps_rate_limits_on() -> None:
    with pytest.raises(ValidationError, match="RATE_LIMIT_ENABLED"):
        prod(rate_limit_enabled=False)


# --- Headers on the real app ------------------------------------------------


@pytest.fixture
async def api() -> httpx.AsyncClient:
    from app.main import create_app

    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://localhost"
    )


async def test_api_answers_carry_security_headers(api: httpx.AsyncClient) -> None:
    r = await api.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403  # even refusals get the headers
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert r.headers["cross-origin-opener-policy"] == "same-origin"
    assert "camera=()" in r.headers["permissions-policy"]
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "strict-transport-security" not in r.headers  # plain http here


async def test_hsts_and_no_store_over_https() -> None:
    async def creds(request: Request) -> JSONResponse:
        return JSONResponse({})

    inner = Starlette(routes=[Route("/api/v1/me", creds)])
    app = ProxyMiddleware(
        SecurityHeadersMiddleware(inner), settings=settings(client_ip_source="x-forwarded-for")
    )
    async with client_for(app) as c:
        r = await c.get(
            "/api/v1/me", headers={"X-Forwarded-Proto": "https", "Authorization": "Bearer x"}
        )
    assert r.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
    assert r.headers["cache-control"] == "no-store"


# --- Body cap ---------------------------------------------------------------


async def test_body_cap_by_content_length_and_by_stream() -> None:
    app = BodyLimitMiddleware(echo_app(), settings=settings(max_body_bytes=2048))
    async with client_for(app) as c:
        ok = await c.post("/api/v1/cart/items", content=b"x" * 2048)
        big = await c.post("/api/v1/cart/items", content=b"x" * 2049)

        async def chunks():
            for _ in range(5):
                yield b"x" * 1000

        streamed = await c.post("/api/v1/cart/items", content=chunks())
    assert ok.json()["size"] == 2048
    assert big.status_code == 413
    assert big.json()["error"]["code"] == "BODY_TOO_LARGE"
    assert streamed.status_code == 413


async def test_admin_uploads_get_the_upload_cap() -> None:
    s = settings(max_body_bytes=2048, upload_max_bytes=10_000)
    app = BodyLimitMiddleware(echo_app(), settings=s)
    async with client_for(app) as c:
        files = {"file": ("a.jpg", b"x" * 9000, "image/jpeg")}
        upload = await c.post("/api/v1/admin/media", files=files)
        public = await c.post("/api/v1/cart/items", files=files)
    assert upload.status_code == 200
    assert public.status_code == 413


async def test_real_app_refuses_huge_json(api: httpx.AsyncClient) -> None:
    r = await api.post(
        "/api/v1/auth/code",
        content=b"{" + b" " * (2 * 1024 * 1024) + b"}",
        headers={"Origin": FRONTEND_ORIGIN, "Content-Type": "application/json"},
    )
    assert r.status_code == 413


# --- Rate limits ------------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_limiter_windows_reset() -> None:
    clock = Clock()
    limiter = RateLimiter(clock)
    rule = next(r for r in RULES if r.name == "checkout")
    for _ in range(rule.limit):
        assert limiter.hit(rule, "1.1.1.1") is None
    assert limiter.hit(rule, "1.1.1.1") == rule.window_seconds
    assert limiter.hit(rule, "2.2.2.2") is None  # other IPs unaffected
    clock.now += rule.window_seconds
    assert limiter.hit(rule, "1.1.1.1") is None


@pytest.mark.parametrize(
    ("method", "path", "rule"),
    [
        ("POST", "/api/v1/checkout", "checkout"),
        ("POST", "/api/v1/checkout/quote", "checkout-quote"),
        ("POST", "/api/v1/orders/abc/payment", "order-payment"),
        ("PATCH", "/api/v1/cart/items/1", "cart"),
        ("POST", "/api/v1/auth/verify", "auth-verify"),
        ("GET", "/api/v1/catalog/products", "search"),
        ("GET", "/api/v1/shipping/areas", "shipping-lookup"),
        ("POST", "/api/v1/shipping/kiriminaja/webhook", "webhooks"),
        ("POST", "/api/v1/payments/midtrans/notification", "webhooks"),
        ("GET", "/api/v1/cart", None),
    ],
)
def test_rules_match_the_routes(method: str, path: str, rule: str | None) -> None:
    found = next((r.name for r in RULES if r.matches(method, path)), None)
    assert found == rule
    assert GLOBAL.matches(method, path)


async def test_middleware_answers_429_with_retry_after() -> None:
    clock = Clock()
    app = RateLimitMiddleware(echo_app(), settings=settings(), limiter=RateLimiter(clock))
    async with client_for(app) as c:
        codes = [(await c.post("/api/v1/checkout")).status_code for _ in range(11)]
        blocked = await c.post("/api/v1/checkout")
        health = [(await c.get("/api/v1/health")).status_code for _ in range(700)]
    assert codes == [200] * 10 + [429]
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert blocked.headers["retry-after"] == "600"
    assert set(health) == {200}


def _verify_app(good_code: str = "123456") -> Starlette:
    async def verify(request: Request) -> JSONResponse:
        body = await request.json()
        ok = body.get("code") == good_code
        return JSONResponse({"ok": ok}, status_code=200 if ok else 400)

    return Starlette(routes=[Route("/api/v1/auth/verify", verify, methods=["POST"])])


async def test_login_verify_allows_5_wrong_codes_a_minute() -> None:
    clock = Clock()
    limiter = RateLimiter(clock)
    app = RateLimitMiddleware(_verify_app(), settings=settings(), limiter=limiter)
    async with client_for(app) as c:
        wrong = [
            (await c.post("/api/v1/auth/verify", json={"code": "000000"})).status_code
            for _ in range(6)
        ]
        blocked = await c.post("/api/v1/auth/verify", json={"code": "123456"})
        clock.now += 60
        after = await c.post("/api/v1/auth/verify", json={"code": "123456"})
    assert wrong == [400] * 5 + [429]
    assert blocked.status_code == 429  # even the right code waits out the minute
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert blocked.headers["retry-after"] == "60"
    assert after.status_code == 200


async def test_successful_logins_do_not_count() -> None:
    app = RateLimitMiddleware(_verify_app(), settings=settings(), limiter=RateLimiter(Clock()))
    async with client_for(app) as c:
        good = [
            (await c.post("/api/v1/auth/verify", json={"code": "123456"})).status_code
            for _ in range(10)
        ]
        wrong = [
            (await c.post("/api/v1/auth/verify", json={"code": "000000"})).status_code
            for _ in range(6)
        ]
    assert good == [200] * 10
    assert wrong == [400] * 5 + [429]


async def test_wrong_codes_are_counted_per_ip() -> None:
    limiter = RateLimiter(Clock())
    app = RateLimitMiddleware(_verify_app(), settings=settings(), limiter=limiter)
    async with client_for(app) as c:
        for _ in range(5):
            await c.post("/api/v1/auth/verify", json={"code": "000000"})
        assert (await c.post("/api/v1/auth/verify", json={"code": "000000"})).status_code == 429
    other = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("10.0.0.10", 1234)),
        base_url="http://shop.test",
    )
    async with other as c:
        assert (await c.post("/api/v1/auth/verify", json={"code": "000000"})).status_code == 400


async def test_global_limit_and_internal_calls() -> None:
    limiter = RateLimiter(Clock())
    s = settings(proxy_secret=SECRET)
    app = ProxyMiddleware(RateLimitMiddleware(echo_app(), settings=s, limiter=limiter), settings=s)
    async with client_for(app) as c:
        browser = [(await c.get("/api/v1/content/faq")).status_code for _ in range(601)]
        ssr = await c.get("/api/v1/content/faq", headers={"X-Petshop-Proxy-Secret": SECRET})
    assert browser[-2:] == [200, 429]
    assert ssr.status_code == 200


async def test_disabled_limiter_lets_everything_through() -> None:
    app = RateLimitMiddleware(echo_app(), settings=settings(rate_limit_enabled=False))
    async with client_for(app) as c:
        codes = {(await c.post("/api/v1/checkout")).status_code for _ in range(20)}
    assert codes == {200}
