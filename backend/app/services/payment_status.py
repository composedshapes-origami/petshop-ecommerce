"""What Midtrans says about a payment → our order (R15, R18, D8, D9).

Two ways in, and both trust only the Status API, never the browser:
1. `handle_notification()`: Midtrans' HTTP notification (the webhook). Checks
   `signature_key`, logs to `payment_notifications`, re-reads the transaction
   from the Status API, then applies it. Idempotent: the same news twice
   changes nothing the second time.
2. `expire_due()`: the backstop for missed webhooks (D9). Unpaid orders past
   their window are re-checked with the Status API; still unpaid ones are
   closed at Midtrans and expired here, which releases stock and the voucher.
   It runs from the worker, from an outside scheduler hitting the jobs
   endpoint, and lazily on shop requests (the Render free plan has no worker).
   An order that never got a Snap token can't have been paid, so it expires
   without asking Midtrans (which may be the reason there's no token).
3. `recheck()`: when the customer opens the payment page of an order that has
   a Snap token, ask the Status API directly, at most every few seconds, so a
   lost notification can't leave a paid order waiting.

Midtrans' dashboard "Test" sends made-up orders (`payment_notif_test_…`) that
aren't signed with our key: they're logged as `test` and answered 200.

Payment windows (R15): 24 h from checkout for VA and cards (the Snap token's
expiry). When Midtrans reports a pending QRIS, GoPay or ShopeePay payment,
the order's window shrinks to 15 minutes from that transaction.
"""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.midtrans import PaymentGateway, PaymentUnavailableError
from app.models.base import utcnow
from app.models.orders import PAID_STATUSES, Order, Payment, PaymentNotification
from app.schemas.cart import JobResult
from app.services import orders as order_service
from app.services import push

log = logging.getLogger(__name__)

WIB = timezone(timedelta(hours=7))
INSTANT_METHODS = frozenset({"qris", "gopay", "shopeepay"})
CLOSED = {"expire": "expired", "cancel": "cancelled", "deny": "cancelled", "failure": "cancelled"}
MIDTRANS_TEST_PREFIX = "payment_notif_test_"
RECHECK_EVERY_SECONDS = 10.0
_last_recheck: dict[uuid.UUID, float] = {}


def method_of(tx: dict[str, Any]) -> str | None:
    """Midtrans' payment_type (+ bank) → our method names (A5)."""
    kind = str(tx.get("payment_type") or "")
    if kind == "bank_transfer":
        if tx.get("permata_va_number"):
            return "permata_va"
        vas = tx.get("va_numbers")
        if isinstance(vas, list) and vas and isinstance(vas[0], dict):
            bank = str(vas[0].get("bank") or "")  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
            return f"{bank}_va"[:30] if bank else "bank_transfer"
        return "bank_transfer"
    if kind == "echannel":
        return "mandiri_bill"
    return kind[:30] or None


def _va(tx: dict[str, Any]) -> str | None:
    if tx.get("permata_va_number"):
        return str(tx["permata_va_number"])[:40]
    vas = tx.get("va_numbers")
    if isinstance(vas, list) and vas and isinstance(vas[0], dict):
        return str(vas[0].get("va_number") or "")[:40] or None  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
    if tx.get("bill_key"):
        return f"{tx.get('biller_code', '')}/{tx['bill_key']}"[:40]
    return None


def _when(value: object) -> datetime | None:
    """Midtrans sends `YYYY-MM-DD HH:MM:SS` in WIB."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=WIB).astimezone(UTC)
    except ValueError:
        return None


def _amount(value: object) -> int | None:
    """ "125000.00" → 125000. Rupiah has no cents in practice (D16)."""
    try:
        text = str(value)
        whole, _, cents = text.partition(".")
        return int(whole) if not cents.strip("0") else None
    except ValueError:
        return None


async def _record_payment(
    session: AsyncSession, order: Order, tx: dict[str, Any]
) -> tuple[Payment, bool]:
    """Upserts the transaction row. True when it's new or its status changed."""
    tx_id = str(tx.get("transaction_id") or "")[:64] or None
    payment = None
    if tx_id:
        payment = (
            await session.exec(select(Payment).where(Payment.transaction_id == tx_id))
        ).first()
    status = str(tx.get("transaction_status") or "")[:20]
    fraud = str(tx["fraud_status"])[:20] if tx.get("fraud_status") else None
    changed = payment is None or payment.status != status or payment.fraud_status != fraud
    if payment is None:
        payment = Payment(order_id=order.id, transaction_id=tx_id)
        session.add(payment)
    payment.method = method_of(tx)
    payment.status = status
    payment.fraud_status = fraud
    payment.gross_amount = _amount(tx.get("gross_amount")) or 0
    payment.va_number = _va(tx)
    payment.paid_at = (
        _when(tx.get("settlement_time")) if status in ("settlement", "capture") else None
    )
    payment.expires_at = _when(tx.get("expiry_time"))
    payment.updated_at = utcnow()
    await session.flush()
    return payment, changed


async def apply_status(
    session: AsyncSession, order: Order, tx: dict[str, Any]
) -> tuple[str, Payment]:
    """Applies a Status API answer to a locked order. Returns the log result and the payment."""
    payment, changed = await _record_payment(session, order, tx)
    status = payment.status
    method = payment.method
    paid = status == "settlement" or (
        status == "capture" and payment.fraud_status in (None, "accept")
    )
    if paid:
        if order.status == "pending_payment":
            await order_service.apply_paid(
                session, order, method=method, at=payment.paid_at or utcnow()
            )
            return "applied", payment
        if order.status in PAID_STATUSES or order.status == "refunded":
            return "duplicate", payment
        # Paid after we expired or cancelled it: stock is gone. Staff must refund (A5 shows it).
        log.warning("order %s was paid after it closed (%s)", order.number, order.status)
        return "paid_after_close", payment
    if status in CLOSED:
        if order.status == "pending_payment":
            await order_service.release_order(
                session,
                order,
                CLOSED[status],  # pyright: ignore[reportArgumentType]
                source="webhook",
                user_id=None,
                note=f"Midtrans: {status}",
            )
            return "applied", payment
        return ("duplicate" if not changed else "ignored"), payment
    if status == "pending" and order.status == "pending_payment":
        if method:
            order.payment_method = method
        started = _when(tx.get("transaction_time"))
        if method in INSTANT_METHODS and started:
            window = started + timedelta(minutes=get_settings().payment_window_instant_minutes)
            if order.expires_at is None or window < order.expires_at:
                order.expires_at = window
        order.updated_at = utcnow()
        await session.flush()
        return ("applied" if changed else "duplicate"), payment
    # capture + challenge, authorize, refund, chargeback, …: recorded for A5, order unchanged.
    return ("ignored" if changed else "duplicate"), payment


async def handle_notification(
    session: AsyncSession, gateway: PaymentGateway, payload: dict[str, Any]
) -> int:
    """The webhook. Returns the HTTP status for Midtrans (it retries on anything but 2xx)."""
    number = str(payload.get("order_id") or "")[:40] or None
    entry = PaymentNotification(
        order_number=number,
        transaction_status=str(payload.get("transaction_status") or "")[:20] or None,
        signature_valid=gateway.verify(payload),
        payload=payload,
    )
    session.add(entry)
    if not entry.signature_valid and not (number or "").startswith(MIDTRANS_TEST_PREFIX):
        await push.bad_signature(session)  # staff with `payments` (R27)
    await session.commit()  # the log survives whatever happens next
    entry_id = entry.id
    if (number or "").startswith(MIDTRANS_TEST_PREFIX):
        await _finish(session, entry_id, "test")
        return 200
    if not entry.signature_valid:
        log.warning("midtrans notification with a bad signature for %s", number)
        await _finish(session, entry_id, "invalid_signature")
        return 401
    try:
        order = (await session.exec(select(Order).where(Order.number == (number or "")))).first()
        if order is None:
            await _finish(session, entry_id, "unknown_order")
            return 200
        tx = await gateway.status(order.number)
        order = await order_service.get_order(session, order.id, lock=True)
        order_id, total, number = order.id, order.total, order.number  # a rollback expires `order`
        problem: tuple[str, str] | None = None
        if tx is None:
            problem = ("ignored", "Status API has no transaction for this order")
        elif mismatch := _mismatch(tx, number, total):
            log.error("midtrans amount or order mismatch for %s", number)
            problem = ("amount_mismatch", mismatch)
        if problem or tx is None:
            await session.rollback()
            result, error = problem or ("ignored", "")
            await _finish(session, entry_id, result, order_id=order_id, checked=True, error=error)
            return 200
        result, payment = await apply_status(session, order, tx)
        row = await session.get(PaymentNotification, entry_id)
        assert row is not None
        row.order_id, row.payment_id = order.id, payment.id
        row.status_api_checked, row.result = True, result
        await session.commit()
        return 200
    except (PaymentUnavailableError, AppError) as err:
        await session.rollback()
        await _finish(session, entry_id, "error", error=f"{err.code}: {err.message}")
        return 503  # Midtrans retries later


def _mismatch(tx: dict[str, Any], number: str, total: int) -> str | None:
    if str(tx.get("order_id")) != number or _amount(tx.get("gross_amount")) != total:
        return f"gross_amount {tx.get('gross_amount')} != total {total}"
    return None


async def recheck(session: AsyncSession, gateway: PaymentGateway, order_id: uuid.UUID) -> str:
    """Ask the Status API about a pending order that has a Snap token, and apply the answer
    like a notification would. Throttled per order; never raises for Midtrans trouble."""
    order = await session.get(Order, order_id)
    if order is None or order.status != "pending_payment" or order.snap_token is None:
        return "skipped"
    now = time.monotonic()
    if now - _last_recheck.get(order_id, -RECHECK_EVERY_SECONDS) < RECHECK_EVERY_SECONDS:
        return "skipped"
    _last_recheck[order_id] = now
    number, total = order.number, order.total
    try:
        tx = await gateway.status(number)
    except PaymentUnavailableError:
        log.info("recheck for %s skipped: Midtrans unavailable", number)
        return "skipped"
    if tx is None:
        return "none"  # not paid with any method yet
    if _mismatch(tx, number, total):
        log.error("midtrans amount or order mismatch for %s (recheck)", number)
        return "mismatch"
    order = await order_service.get_order(session, order_id, lock=True)
    if order.status != "pending_payment":
        await session.rollback()
        return "skipped"
    result, _ = await apply_status(session, order, tx)
    await session.commit()
    if result == "applied":
        log.info("recheck applied %s for %s", tx.get("transaction_status"), number)
    return result


async def _finish(
    session: AsyncSession,
    entry_id: uuid.UUID,
    result: str,
    *,
    order_id: uuid.UUID | None = None,
    checked: bool = False,
    error: str | None = None,
) -> None:
    row = await session.get(PaymentNotification, entry_id)
    if row is None:  # pragma: no cover
        return
    row.result, row.status_api_checked = result, checked
    if order_id:
        row.order_id = order_id
    if error:
        row.error = error[:300]
    await session.commit()


# ---------------------------------------------------------------- expiry backstop (D9)


async def settle_overdue(
    session: AsyncSession, gateway: PaymentGateway, order_id: uuid.UUID
) -> str:
    """One overdue unpaid order: paid, expired, or left alone. Midtrans is asked before locking."""
    order = await session.get(Order, order_id)
    if order is None or order.status != "pending_payment":
        return "skipped"
    if order.expires_at is None or order.expires_at > utcnow():
        return "skipped"
    try:
        # No Snap token = the customer never saw a way to pay: nothing to ask Midtrans.
        tx = None if order.snap_token is None else await gateway.status(order.number)
        if tx is not None and tx.get("transaction_status") == "pending":
            tx = await gateway.expire(order.number)
    except PaymentUnavailableError:
        log.warning("expiry check for %s skipped: Midtrans unavailable", order.number)
        return "skipped"
    order = await order_service.get_order(session, order_id, lock=True)
    if order.status != "pending_payment":
        await session.rollback()
        return "skipped"
    if tx is None:
        await order_service.release_order(
            session, order, "expired", source="system", user_id=None, note="Waktu pembayaran habis"
        )
        await session.commit()
        return "expired"
    if tx.get("transaction_status") == "pending":
        await session.rollback()  # Midtrans refused to close it; try again next round
        return "skipped"
    result, payment = await apply_status(session, order, tx)
    await session.commit()
    if result != "applied":
        return "skipped"
    return "paid" if payment.status in ("settlement", "capture") else "expired"


async def expire_due(session: AsyncSession, gateway: PaymentGateway, limit: int = 20) -> JobResult:
    # Whichever runs first (worker, expire-orders job, lazy sweep) sends the 30-minute
    # payment reminder; each order gets it once (R27).
    await push.remind_expiring(session)
    ids = (
        await session.exec(
            select(Order.id)
            .where(Order.status == "pending_payment", col(Order.expires_at) < utcnow())
            .order_by(col(Order.expires_at))
            .limit(limit)
        )
    ).all()
    await session.commit()
    done = JobResult(checked=len(ids), expired=0, paid=0)
    for order_id in ids:
        outcome = await settle_overdue(session, gateway, order_id)
        if outcome == "expired":
            done.expired += 1
        elif outcome == "paid":
            done.paid += 1
    return done


_last_sweep = 0.0
SWEEP_EVERY_SECONDS = 60


async def sweep_soon(factory: async_sessionmaker[AsyncSession], gateway: PaymentGateway) -> None:
    """For BackgroundTasks on shop requests: at most once a minute per process (no worker on
    Render's free plan). Never raises."""
    global _last_sweep
    now = time.monotonic()
    if now - _last_sweep < SWEEP_EVERY_SECONDS:
        return
    _last_sweep = now
    try:
        async with factory() as session:
            result = await expire_due(session, gateway)
            await push.run_alerts(session)  # Render has no worker: staff alerts, broadcasts
        if result.expired or result.paid:
            log.info("expiry sweep: %s", result.model_dump())
    except Exception:
        log.exception("expiry sweep failed")
