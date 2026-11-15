"""Payments behind one small interface (R15, D8). Services depend on PaymentGateway.

`MidtransGateway` talks to Midtrans Snap and the Core API's status and expire
endpoints; `FakePaymentGateway` stands in for tests and local runs.

Plain words, for whoever reads this next:
- **Snap** is Midtrans' hosted payment popup. We ask Midtrans for a *Snap token*
  for an order; the browser opens the popup with it (snap.js + client key).
- Midtrans then POSTs an **HTTP notification** (our webhook) whenever the
  transaction changes. We check its `signature_key`, then ask the **Status API**
  what the transaction really is, and only that answer changes the order.
"""

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class SnapToken:
    token: str
    redirect_url: str


KeyKind = Literal["sandbox", "standard", "unknown", "missing"]


def key_kind(key: str | None, which: Literal["server", "client"]) -> KeyKind:
    """What a Midtrans key looks like, from its prefix only. Never reveals the key.

    Older sandbox keys start `SB-Mid-…`. Newer accounts get `Mid-…` keys in both
    sandbox and production, so `standard` says nothing about the mode."""
    if not key:
        return "missing"
    if key.startswith(f"SB-Mid-{which}-"):
        return "sandbox"
    if key.startswith(f"Mid-{which}-"):
        return "standard"
    return "unknown"


@dataclass(frozen=True)
class SnapFailure:
    """Midtrans' last refusal of a Snap token, kept so admins can see why (no secrets)."""

    at: datetime
    http_status: int | None
    messages: list[str]


@dataclass(frozen=True)
class GatewayCheck:
    provider: str
    sandbox: bool | None
    server_key: KeyKind
    client_key: KeyKind
    auth_ok: bool | None
    """True: Midtrans accepted the server key. False: refused. None: couldn't tell."""
    message: str
    hints: list[str] = field(default_factory=lambda: [])
    last_snap_error: SnapFailure | None = None


class PaymentUnavailableError(AppError):
    def __init__(self, detail: str = "") -> None:
        super().__init__(
            "PAYMENT_UNAVAILABLE",
            "Pembayaran sedang tidak bisa dibuka. Coba lagi sebentar.",
            503,
            {"reason": detail[:200]} if detail else None,
        )


def signature(order_id: str, status_code: str, gross_amount: str, server_key: str) -> str:
    """D8: SHA512(order_id + status_code + gross_amount + server_key), hex."""
    raw = f"{order_id}{status_code}{gross_amount}{server_key}".encode()
    return hashlib.sha512(raw).hexdigest()


def signature_ok(notification: dict[str, Any], server_key: str) -> bool:
    given = notification.get("signature_key")
    parts = [notification.get(k) for k in ("order_id", "status_code", "gross_amount")]
    if not isinstance(given, str) or not all(isinstance(p, str) for p in parts):
        return False
    order_id, status_code, gross = (str(p) for p in parts)
    expected = signature(order_id, status_code, gross, server_key)
    return hmac.compare_digest(given.lower().encode(), expected.encode())


class PaymentGateway(Protocol):
    name: str

    @property
    def client_key(self) -> str | None: ...
    @property
    def snap_js_url(self) -> str | None:
        """None for the fake gateway: the payment page shows test buttons instead."""
        ...

    def verify(self, notification: dict[str, Any]) -> bool: ...
    async def create_snap(self, payload: dict[str, Any]) -> SnapToken: ...
    async def status(self, order_id: str) -> dict[str, Any] | None:
        """The transaction as Midtrans sees it, or None if there's none yet."""
        ...

    async def expire(self, order_id: str) -> dict[str, Any] | None:
        """Close a pending transaction so it can't be paid any more. None if there's none."""
        ...

    async def check(self) -> GatewayCheck:
        """Admin diagnostics: is the setup right, and does Midtrans accept our server key?"""
        ...


_gateway: PaymentGateway | None = None


def get_payment_gateway() -> PaymentGateway:
    global _gateway
    if _gateway is None:
        settings = get_settings()
        if settings.payment_gateway == "fake":
            from app.integrations.midtrans.fake import FakePaymentGateway

            _gateway = FakePaymentGateway()
        else:
            from app.integrations.midtrans.client import MidtransGateway

            _gateway = MidtransGateway(settings)
    return _gateway
