"""Request body caps and per-IP rate limits (N2, D39).

Both run before FastAPI parses anything, so a flood or a huge body costs a
dictionary lookup, not a database round trip.

**Rate limits are in memory, per process.** One process on Render; compose.prod
runs 2 uvicorn workers, so a client gets up to twice the numbers there. That's
fine for stopping floods and scripted abuse. The precise, shared limits that
matter for money or accounts stay in Postgres: login codes (D21) and voucher
guesses (R14).
"""

import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings
from app.core.errors import error_response

# --- Body size --------------------------------------------------------------

UPLOAD_PREFIX = "/api/v1/admin/"
UPLOAD_SLACK = 64 * 1024  # multipart boundaries and form fields around the file


class _TooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """413 for bodies over the cap, by Content-Length up front or while streaming."""

    def __init__(self, app: ASGIApp, *, settings: Settings) -> None:
        self.app = app
        self.default = settings.max_body_bytes
        self.upload = settings.upload_max_bytes + UPLOAD_SLACK

    def limit_for(self, scope: Scope) -> int:
        content_type = _header(scope, b"content-type") or ""
        path: str = scope["path"]
        if path.startswith(UPLOAD_PREFIX) and content_type.startswith("multipart/form-data"):
            return max(self.upload, self.default)
        return self.default

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        limit = self.limit_for(scope)
        declared = _header(scope, b"content-length")
        if declared is not None and (not declared.isdigit() or int(declared) > limit):
            await _too_large(limit)(scope, receive, send)
            return

        received = 0
        exceeded = False
        started = False

        async def counting_receive() -> Message:
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    raise _TooLarge
            return message

        async def guarded_send(message: Message) -> None:
            nonlocal started
            if exceeded:  # the app's own error page for _TooLarge; ours goes instead
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except _TooLarge:
            pass
        if exceeded and not started:
            await _too_large(limit)(scope, receive, send)


def _too_large(limit: int):
    return error_response(413, "BODY_TOO_LARGE", "Permintaan terlalu besar.", {"max_bytes": limit})


# --- Rate limits ------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    window_seconds: int
    matches: Callable[[str, str], bool]
    """(method, path) → does this rule count the request."""
    failures_only: bool = False
    """Count only requests that fail (status ≥ 400): a successful one is refunded."""


def _post(pattern: str) -> Callable[[str, str], bool]:
    rx = re.compile(pattern)
    return lambda method, path: method == "POST" and rx.fullmatch(path) is not None


def _writes(prefix: str) -> Callable[[str, str], bool]:
    return lambda method, path: method not in ("GET", "HEAD", "OPTIONS") and path.startswith(prefix)


def _reads(prefix: str) -> Callable[[str, str], bool]:
    return lambda method, path: method == "GET" and path.startswith(prefix)


V1 = "/api/v1"
# A request counts against the first matching specific rule *and* the global one.
RULES: tuple[Rule, ...] = (
    # 5 wrong login codes a minute per IP, across codes and emails (D48). Each code
    # also burns after 5 wrong tries (D21). A successful login doesn't count.
    Rule("auth-verify", 5, 60, _post(f"{V1}/auth/verify"), failures_only=True),
    Rule("auth-refresh", 60, 60, _post(f"{V1}/auth/(refresh|logout)")),
    # Placing orders reserves stock (D9); a script could lock the shelf for 24 h.
    Rule("checkout", 10, 600, _post(f"{V1}/checkout")),
    Rule("checkout-quote", 60, 60, _writes(f"{V1}/checkout/")),
    Rule("order-payment", 20, 600, _post(f"{V1}/orders/[^/]+/payment")),
    Rule("cart", 120, 60, _writes(f"{V1}/cart")),
    Rule("addresses", 30, 60, _writes(f"{V1}/addresses")),
    Rule("push", 30, 60, _writes(f"{V1}/push/")),
    # Area lookups cost a KiriminAja call on a cache miss (D37).
    Rule("shipping-lookup", 60, 60, _reads(f"{V1}/shipping/")),
    Rule("search", 120, 60, _reads(f"{V1}/catalog/")),
    # Server-to-server; generous, but a flood stops here instead of at the database.
    Rule("webhooks", 300, 60, _writes(f"{V1}/shipping/kiriminaja/")),
    Rule("webhooks", 300, 60, _writes(f"{V1}/payments/midtrans/")),
)
GLOBAL = Rule("global", 600, 60, lambda _m, path: path.startswith("/api/"))
NOT_LIMITED = frozenset({"/api/v1/health"})
MAX_KEYS = 50_000


class RateLimiter:
    """Fixed windows per (rule, IP). Memory is capped: expired windows are swept."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.windows: dict[tuple[str, str], tuple[float, int]] = {}

    def hit(self, rule: Rule, ip: str) -> int | None:
        """Counts one request. Returns seconds to wait if over the limit, else None."""
        now = self.clock()
        key = (rule.name, ip)
        start, count = self.windows.get(key, (now, 0))
        if now - start >= rule.window_seconds:
            start, count = now, 0
        if count >= rule.limit:
            return max(1, math.ceil(start + rule.window_seconds - now))
        if len(self.windows) >= MAX_KEYS and key not in self.windows:
            self._sweep(now)
        self.windows[key] = (start, count + 1)
        return None

    def refund(self, rule: Rule, ip: str) -> None:
        """Takes back one counted request, e.g. a login that succeeded."""
        key = (rule.name, ip)
        if key in self.windows:
            start, count = self.windows[key]
            self.windows[key] = (start, max(0, count - 1))

    def _sweep(self, now: float) -> None:
        longest = max(r.window_seconds for r in (*RULES, GLOBAL))
        self.windows = {k: v for k, v in self.windows.items() if now - v[0] < longest}
        if len(self.windows) >= MAX_KEYS:  # still full: a flood of distinct IPs
            self.windows.clear()


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp, *, settings: Settings, limiter: RateLimiter | None = None):
        self.app = app
        self.enabled = settings.rate_limit_enabled
        self.limiter = limiter or RateLimiter()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            not self.enabled
            or scope["type"] != "http"
            or scope["method"] == "OPTIONS"
            or scope.get("state", {}).get("internal")  # the SSR server's own calls
        ):
            await self.app(scope, receive, send)
            return
        method: str = scope["method"]
        path: str = scope["path"]
        client = scope.get("client")
        ip = client[0] if client else "unknown"
        specific: Rule | None = None
        if path not in NOT_LIMITED:
            specific = next((r for r in RULES if r.matches(method, path)), None)
            for rule in (specific, GLOBAL):
                if rule is None or not rule.matches(method, path):
                    continue
                wait = self.limiter.hit(rule, ip)
                if wait is not None:
                    response = error_response(
                        429,
                        "RATE_LIMITED",
                        "Terlalu banyak permintaan. Coba lagi sebentar lagi.",
                        {"retry_after": wait},
                    )
                    response.headers["Retry-After"] = str(wait)
                    await response(scope, receive, send)
                    return
        if specific is None or not specific.failures_only:
            await self.app(scope, receive, send)
            return

        # Counted up front so parallel guesses can't all slip past; refunded on success.
        status = 500

        async def watching_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watching_send)
        finally:
            if status < 400:
                self.limiter.refund(specific, ip)


def _header(scope: Scope, name: bytes) -> str | None:
    raw: list[tuple[bytes, bytes]] = scope["headers"]
    for key, value in raw:
        if key == name:
            return value.decode("latin-1")
    return None
