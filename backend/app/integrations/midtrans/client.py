"""Midtrans Snap + Core API client (R15, D8). Sandbox unless APP_ENV=production.

Auth is HTTP Basic with the server key as the username and an empty password.
The server key never leaves the backend; the browser only gets the client key.
"""

import logging
import secrets
from datetime import UTC, datetime
from typing import Any, cast
from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.integrations.midtrans import (
    GatewayCheck,
    PaymentUnavailableError,
    SnapFailure,
    SnapToken,
    key_kind,
    signature_ok,
)

log = logging.getLogger(__name__)

URLS = {
    True: {
        "snap": "https://app.sandbox.midtrans.com/snap/v1/transactions",
        "snap_js": "https://app.sandbox.midtrans.com/snap/snap.js",
        "api": "https://api.sandbox.midtrans.com",
    },
    False: {
        "snap": "https://app.midtrans.com/snap/v1/transactions",
        "snap_js": "https://app.midtrans.com/snap/snap.js",
        "api": "https://api.midtrans.com",
    },
}


class MidtransGateway:
    name = "midtrans"

    def __init__(self, settings: Settings) -> None:
        self._server_key = settings.midtrans_server_key or ""
        self._client_key = settings.midtrans_client_key
        self._sandbox = settings.midtrans_is_sandbox
        self._urls = URLS[self._sandbox]
        self.last_snap_error: SnapFailure | None = None

    @property
    def client_key(self) -> str | None:
        return self._client_key

    @property
    def snap_js_url(self) -> str | None:
        return self._urls["snap_js"]

    def verify(self, notification: dict[str, Any]) -> bool:
        return bool(self._server_key) and signature_ok(notification, self._server_key)

    async def _request(self, method: str, url: str, body: dict[str, Any] | None = None) -> Any:
        if not self._server_key:
            raise PaymentUnavailableError("MIDTRANS_SERVER_KEY is not set")
        try:
            async with httpx.AsyncClient(timeout=20, auth=(self._server_key, "")) as client:
                res = await client.request(
                    method, url, json=body, headers={"Accept": "application/json"}
                )
        except httpx.HTTPError as exc:
            log.warning("midtrans %s failed: %s", url.rsplit("/", 1)[-1], type(exc).__name__)
            raise PaymentUnavailableError(type(exc).__name__) from exc
        try:
            data: Any = res.json()
        except ValueError as exc:
            raise PaymentUnavailableError(f"HTTP {res.status_code}, not JSON") from exc
        return res.status_code, data

    def _snap_failed(self, http_status: int | None, messages: list[str]) -> None:
        self.last_snap_error = SnapFailure(
            at=datetime.now(UTC), http_status=http_status, messages=[m[:300] for m in messages[:5]]
        )

    async def create_snap(self, payload: dict[str, Any]) -> SnapToken:
        try:
            status, data = await self._request("POST", self._urls["snap"], payload)
        except PaymentUnavailableError as exc:
            reason = (exc.details or {}).get("reason", "")
            self._snap_failed(None, [str(reason) or "Midtrans tidak bisa dihubungi"])
            raise
        if status not in (200, 201) or not isinstance(data, dict) or "token" not in data:
            raw = (
                cast(dict[str, Any], data).get("error_messages") if isinstance(data, dict) else None
            )
            messages = [str(m) for m in cast(list[object], raw)] if isinstance(raw, list) else []
            log.warning("midtrans snap refused (%s): %s", status, messages)
            self._snap_failed(status, messages or [f"HTTP {status}"])
            raise PaymentUnavailableError(f"HTTP {status}")
        self.last_snap_error = None
        body: dict[str, Any] = data  # pyright: ignore[reportUnknownVariableType]
        return SnapToken(token=str(body["token"]), redirect_url=str(body.get("redirect_url", "")))

    async def _core(self, method: str, order_id: str, action: str) -> dict[str, Any] | None:
        url = f"{self._urls['api']}/v2/{quote(order_id, safe='')}/{action}"
        status, data = await self._request(method, url)
        if not isinstance(data, dict):
            raise PaymentUnavailableError(f"HTTP {status}")
        body: dict[str, Any] = data  # pyright: ignore[reportUnknownVariableType]
        # Midtrans puts its own status in the body; "404" = no transaction for this order yet.
        code = str(body.get("status_code", status))
        if code == "404":
            return None
        if not code.startswith("2") and code != "407":  # 407 = already expired
            log.warning("midtrans %s answered %s", action, code)
            raise PaymentUnavailableError(f"status_code {code}")
        return body

    async def status(self, order_id: str) -> dict[str, Any] | None:
        return await self._core("GET", order_id, "status")

    async def expire(self, order_id: str) -> dict[str, Any] | None:
        try:
            await self._core("POST", order_id, "expire")
        except PaymentUnavailableError:
            # Refused, e.g. because it was paid a moment ago. The status says what it is now.
            log.info("midtrans expire refused for an order; re-reading its status")
        return await self.status(order_id)

    async def check(self) -> GatewayCheck:
        """Asks the Status API about an order id that can't exist: a known key gets
        Midtrans' "404 transaction doesn't exist", an unknown one gets 401. Nothing is created."""
        mode = "sandbox" if self._sandbox else "production"
        server, client = key_kind(self._server_key, "server"), key_kind(self._client_key, "client")
        hints: list[str] = []
        for name, kind in (("Server key", server), ("Client key", client)):
            if kind == "sandbox" and not self._sandbox:
                hints.append(f"{name} adalah key sandbox (SB-…), tapi server mode production.")
            if kind == "unknown":
                prefix = "Mid-server-" if name == "Server key" else "Mid-client-"
                hints.append(f"{name} tidak berawalan {prefix}…; cek salinannya.")
            if kind == "missing":
                env = "MIDTRANS_SERVER_KEY" if name == "Server key" else "MIDTRANS_CLIENT_KEY"
                hints.append(f"{env} belum diisi di backend.")

        def result(ok: bool | None, message: str) -> GatewayCheck:
            return GatewayCheck(
                provider="midtrans",
                sandbox=self._sandbox,
                server_key=server,
                client_key=client,
                auth_ok=ok,
                message=message,
                hints=hints,
                last_snap_error=self.last_snap_error,
            )

        if not self._server_key:
            return result(False, "Server key belum diisi, jadi pembayaran tidak bisa dibuka.")
        probe = f"CEK-{secrets.token_hex(6)}"
        try:
            status, data = await self._request("GET", f"{self._urls['api']}/v2/{probe}/status")
        except PaymentUnavailableError as exc:
            reason = (exc.details or {}).get("reason", "")
            return result(None, f"Midtrans tidak bisa dihubungi ({reason}).")
        body = cast(dict[str, Any], data) if isinstance(data, dict) else {}
        code = str(body.get("status_code", status))
        text = str(body.get("status_message", ""))[:200]
        if code == "404":
            return result(True, f"Server key diterima Midtrans ({mode}).")
        if code == "401":
            return result(
                False,
                f"Server key ditolak Midtrans ({mode}): {text or 'unauthorized'}. Salin ulang "
                "Server Key dari Settings → Access Keys di dashboard Midtrans mode yang sama.",
            )
        return result(None, f"Midtrans menjawab {code}: {text}")
