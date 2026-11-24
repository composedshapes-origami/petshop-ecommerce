"""Security headers on every API response (N2, D30, D39).

Caddy sets the same ones in compose.prod, but Render has no Caddy (D34), so
the app sets them itself. API answers are JSON, so their CSP forbids
everything; the storefront's real CSP comes from the SSR server.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

COMMON: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Frame-Options": "DENY",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
HSTS = "max-age=31536000; includeSubDomains"
# Swagger UI (dev only, D15) loads its own scripts and styles.
NO_CSP_PREFIXES = ("/api/docs", "/media/")


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope["path"]
        https = scope.get("scheme") == "https"
        has_credentials = any(k in (b"authorization", b"cookie") for k, _ in scope["headers"])

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in COMMON.items():
                    headers.setdefault(name, value)
                if not path.startswith(NO_CSP_PREFIXES):
                    headers.setdefault("Content-Security-Policy", API_CSP)
                if https:
                    headers.setdefault("Strict-Transport-Security", HSTS)
                # Personal data must not sit in a shared or browser cache.
                if has_credentials and path.startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        await self.app(scope, receive, send_with_headers)
