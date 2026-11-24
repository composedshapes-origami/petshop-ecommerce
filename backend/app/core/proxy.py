"""The browser's real IP and scheme behind a proxy (D30, D39).

uvicorn's own `--proxy-headers --forwarded-allow-ips=*` takes the *leftmost*
X-Forwarded-For entry, which the client writes itself, so anyone could dodge
the per-IP limits. uvicorn now runs without proxy headers and this middleware
decides instead, from `CLIENT_IP_SOURCE`:

- `peer`: the TCP peer. Nothing forwarded is trusted (local runs, tests).
- `x-forwarded-for`: the entry `TRUSTED_PROXY_HOPS` from the right. Caddy
  replaces X-Forwarded-For with the peer it saw, so compose.prod uses 1.
- `true-client-ip`: Cloudflare's header, which Render's edge overwrites on
  every request, so a client can't set it.

On Render the browser's calls reach FastAPI through the frontend's /api proxy
(D34), so Cloudflare's header names the frontend there. The proxy sends
`X-Petshop-Client-IP` with `X-Petshop-Proxy-Secret`; with the right secret
that IP wins. Without it, both headers are ignored. The SSR server's own
API calls send the secret without a client IP: they are marked `internal` in
`scope["state"]`, so the per-IP limits (D39) don't lump every page view into
the frontend's one IP.

When a proxy is trusted, X-Forwarded-Proto sets the scheme, so `request.url`
is https and, in production, a plain-http request gets a 308 to https.
"""

import hmac
import ipaddress

from starlette.datastructures import URL
from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings

CLIENT_IP_HEADER = b"x-petshop-client-ip"
PROXY_SECRET_HEADER = b"x-petshop-proxy-secret"
# Platform health checks call the container directly over plain http.
NO_REDIRECT_PATHS = frozenset({"/api/v1/health"})


def _valid_ip(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


class ProxyMiddleware:
    def __init__(self, app: ASGIApp, *, settings: Settings) -> None:
        self.app = app
        self.source = settings.client_ip_source
        self.hops = settings.trusted_proxy_hops
        self.secret = (settings.proxy_secret or "").encode() or None
        self.redirect_http = settings.is_production and self.source != "peer"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = _headers(scope)
        trusted = self._from_our_proxy(headers)
        ip = _valid_ip(headers.get(CLIENT_IP_HEADER)) if trusted else None
        if trusted and ip is None:
            scope.setdefault("state", {})["internal"] = True
        ip = ip or self.forwarded_ip(headers)
        if ip is not None:
            client = scope.get("client")
            scope["client"] = (ip, client[1] if client else 0)
        if self.source != "peer":
            proto = headers.get(b"x-forwarded-proto", "").split(",")[0].strip().lower()
            if proto in ("http", "https"):
                scope["scheme"] = proto if scope["type"] == "http" else proto.replace("http", "ws")
            if (
                self.redirect_http
                and proto == "http"
                and scope["type"] == "http"
                and scope["path"] not in NO_REDIRECT_PATHS
            ):
                url = URL(scope=scope).replace(scheme="https")
                await RedirectResponse(str(url), status_code=308)(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _from_our_proxy(self, headers: dict[bytes, str]) -> bool:
        given = headers.get(PROXY_SECRET_HEADER, "").encode()
        return self.secret is not None and bool(given) and hmac.compare_digest(given, self.secret)

    def forwarded_ip(self, headers: dict[bytes, str]) -> str | None:
        if self.source == "x-forwarded-for":
            entries = [e.strip() for e in headers.get(b"x-forwarded-for", "").split(",")]
            entries = [e for e in entries if e]
            return _valid_ip(entries[-self.hops]) if len(entries) >= self.hops else None
        if self.source == "true-client-ip":
            return _valid_ip(headers.get(b"true-client-ip"))
        return None


def _headers(scope: Scope) -> dict[bytes, str]:
    """Header name → value. Repeated headers are joined with commas, as HTTP allows."""
    found: dict[bytes, str] = {}
    raw: list[tuple[bytes, bytes]] = scope["headers"]
    for key, value in raw:
        text = value.decode("latin-1")
        found[key] = f"{found[key]}, {text}" if key in found else text
    return found
