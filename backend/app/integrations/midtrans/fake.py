"""A stand-in for Midtrans (PAYMENT_GATEWAY=fake), for tests and local runs.

It keeps transactions in memory and can produce correctly signed notifications,
so the real webhook code runs end to end without a Midtrans account.
"""

import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.integrations.midtrans import (
    GatewayCheck,
    PaymentUnavailableError,
    SnapToken,
    signature,
    signature_ok,
)

FAKE_SERVER_KEY = "fake-server-key"
WIB = timedelta(hours=7)


@dataclass
class FakePaymentGateway:
    name: str = "fake"
    server_key: str = FAKE_SERVER_KEY
    down: bool = False
    snaps: list[dict[str, Any]] = field(default_factory=lambda: [])
    transactions: dict[str, dict[str, Any]] = field(default_factory=lambda: {})

    @property
    def client_key(self) -> str | None:
        return None

    @property
    def snap_js_url(self) -> str | None:
        return None

    def verify(self, notification: dict[str, Any]) -> bool:
        return signature_ok(notification, self.server_key)

    async def create_snap(self, payload: dict[str, Any]) -> SnapToken:
        if self.down:
            raise PaymentUnavailableError("fake gateway is down")
        self.snaps.append(payload)
        token = f"fake-{secrets.token_hex(8)}"
        return SnapToken(token=token, redirect_url=f"https://fake.midtrans.test/snap/{token}")

    async def status(self, order_id: str) -> dict[str, Any] | None:
        if self.down:
            raise PaymentUnavailableError("fake gateway is down")
        tx = self.transactions.get(order_id)
        return dict(tx) if tx else None

    async def check(self) -> GatewayCheck:
        return GatewayCheck(
            provider="fake",
            sandbox=None,
            server_key="missing",
            client_key="missing",
            auth_ok=not self.down,
            message="Pembayaran palsu (PAYMENT_GATEWAY=fake): tidak memakai Midtrans.",
        )

    async def expire(self, order_id: str) -> dict[str, Any] | None:
        tx = self.transactions.get(order_id)
        if tx and tx["transaction_status"] == "pending":
            self.set(order_id, tx["gross_amount"], "expire", tx["payment_type"])
        return await self.status(order_id)

    def set(
        self,
        order_id: str,
        gross_amount: str,
        transaction_status: str,
        payment_type: str = "qris",
        *,
        fraud_status: str | None = None,
        at: datetime | None = None,
    ) -> dict[str, Any]:
        """Record what Midtrans would now say about the order, and return its notification."""
        status_code = {"pending": "201", "deny": "202", "expire": "407"}.get(
            transaction_status, "200"
        )
        old = self.transactions.get(order_id, {})
        when = (at or datetime.now(UTC)) + WIB
        tx: dict[str, Any] = {
            "transaction_id": old.get("transaction_id") or secrets.token_hex(16),
            "order_id": order_id,
            "gross_amount": gross_amount,
            "payment_type": payment_type,
            "transaction_status": transaction_status,
            "transaction_time": old.get("transaction_time") or when.strftime("%Y-%m-%d %H:%M:%S"),
            "status_code": status_code,
            "currency": "IDR",
        }
        if transaction_status in ("settlement", "capture"):
            tx["settlement_time"] = when.strftime("%Y-%m-%d %H:%M:%S")
        if fraud_status:
            tx["fraud_status"] = fraud_status
        elif payment_type == "credit_card":
            tx["fraud_status"] = "accept"
        if payment_type == "bank_transfer":
            tx["va_numbers"] = [{"bank": "bca", "va_number": "12345678901"}]
        self.transactions[order_id] = tx
        return {
            **tx,
            "signature_key": signature(order_id, status_code, gross_amount, self.server_key),
        }
