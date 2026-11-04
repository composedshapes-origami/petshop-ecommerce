"""Origin check against cross-site request forgery (D30).

CORS only controls which sites may *read* our responses. A cross-site form
or `fetch(..., {mode: "no-cors"})` can still *send* a POST that rides on the
refresh cookie. So every state-changing request to the API must carry an
`Origin` header that is in `CORS_ORIGINS`. Browsers always send `Origin` on
POST, PUT, PATCH and DELETE, so real users never notice this.

Server-to-server callers that can't send our Origin (the Midtrans webhook,
D8) are listed in `exempt_paths` and must authenticate some other way
(Midtrans: `signature_key` + Status API re-check).
"""

from collections.abc import Iterable

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import normalize_origin
from app.core.errors import error_response

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class OriginCheckMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_origins: Iterable[str],
        path_prefix: str = "/api/",
        exempt_paths: Iterable[str] = (),
    ) -> None:
        self.app = app
        self.allowed = frozenset(normalize_origin(o) for o in allowed_origins)
        self.path_prefix = path_prefix
        self.exempt = frozenset(exempt_paths)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._needs_check(scope):
            await self.app(scope, receive, send)
            return
        origin = _header(scope, b"origin")
        if origin is not None and normalize_origin(origin) in self.allowed:
            await self.app(scope, receive, send)
            return
        response = error_response(
            403,
            "BAD_ORIGIN",
            "This request must come from the shop's own website.",
            {"origin": origin},
        )
        await response(scope, receive, send)

    def _needs_check(self, scope: Scope) -> bool:
        path: str = scope["path"]
        method: str = scope["method"]
        return (
            method not in SAFE_METHODS
            and path.startswith(self.path_prefix)
            and path not in self.exempt
        )


def _header(scope: Scope, name: bytes) -> str | None:
    headers: list[tuple[bytes, bytes]] = scope["headers"]
    for key, value in headers:
        if key == name:
            return value.decode("latin-1")
    return None
