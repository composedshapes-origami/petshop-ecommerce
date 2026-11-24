"""Checkout (R13-R16, D6, D8, D9, D16).

`place_order()` turns the server cart into an order in one transaction:
lock the variants (in ID order), re-read prices, reserve stock, apply the
voucher with its row locked, snapshot items and address, clear the cart.
Only after that commit does it ask Midtrans for a Snap token, so no row lock
is ever held while waiting on a third party. If Midtrans is down the order
still exists, and the payment page asks again (`ensure_snap`).

Money is integer rupiah throughout; percentage discounts round down (D16).
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import ColumnElement, func
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.midtrans import PaymentGateway, PaymentUnavailableError
from app.integrations.shipping import ShippingProvider
from app.integrations.storage import ObjectStorage
from app.models.auth import User
from app.models.base import utcnow
from app.models.cart import RateEvent
from app.models.orders import (
    PAID_STATUSES,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
)
from app.models.vouchers import Voucher, VoucherRedemption
from app.schemas.cart import (
    AddressIn,
    CartRead,
    CheckoutIn,
    CheckoutRead,
    CustomerOrderItem,
    CustomerOrderListItem,
    CustomerOrderRead,
    CustomerStatusEvent,
    OrderGroup,
    PaymentSession,
    QuoteIn,
    QuoteRead,
    ShippingService,
)
from app.schemas.common import PageParams
from app.services import addresses as address_service
from app.services import attribution as attribution_service
from app.services import cart as cart_service
from app.services import orders as order_service
from app.services import payment_status
from app.services import shipping as shipping_service
from app.services import stock as stock_service
from app.services import vouchers as voucher_service
from app.services.stock import StockChange
from app.services.vouchers import CartLine as VoucherLine
from app.services.vouchers import VoucherContext

# R15, D8. Snap codes: QRIS is `other_qris`, Mandiri bill payment is `echannel`.
ENABLED_PAYMENTS = [
    "credit_card",
    "other_qris",
    "gopay",
    "shopeepay",
    "bca_va",
    "bni_va",
    "bri_va",
    "echannel",
    "permata_va",
]
VOUCHER_FAILS_PER_HOUR = 20
"""N2: wrong or refused voucher codes per customer per hour."""


# ---------------------------------------------------------------- vouchers


@dataclass(frozen=True)
class Discount:
    voucher: Voucher | None
    discount: int
    shipping_discount: int
    eligible: set[uuid.UUID]
    """Product IDs the discount spreads over (all when the voucher isn't scoped)."""


async def _voucher_fails(session: AsyncSession, user_id: uuid.UUID) -> int:
    since = utcnow() - timedelta(hours=1)
    return (
        await session.exec(
            select(func.count())
            .select_from(RateEvent)
            .where(RateEvent.key == f"voucher:{user_id}", col(RateEvent.created_at) >= since)
        )
    ).one()


def _refused(code: str) -> AppError:
    return AppError(code, "Voucher tidak bisa dipakai.", 422, {"field": "voucher_code"})


async def apply_voucher(
    session: AsyncSession,
    user_id: uuid.UUID,
    code: str | None,
    lines: list[VoucherLine],
    shipping_cost: int,
    *,
    lock: bool,
) -> Discount:
    """R14 through `vouchers.evaluate`. With `lock`, the voucher row is locked (checkout)."""
    if not code:
        return Discount(None, 0, 0, set())
    if await _voucher_fails(session, user_id) >= VOUCHER_FAILS_PER_HOUR:
        raise AppError(
            "RATE_LIMITED",
            "Terlalu banyak percobaan voucher. Coba lagi nanti.",
            429,
            {"retry_after": 3600},
        )
    stmt = select(Voucher).where(Voucher.code == code.strip().upper())
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    voucher = (await session.exec(stmt)).first()
    if voucher is None:
        raise _refused("VOUCHER_NOT_FOUND")
    rules = await voucher_service.rules_of(session, voucher)
    uses = (
        await session.exec(
            select(func.count())
            .select_from(VoucherRedemption)
            .where(
                VoucherRedemption.voucher_id == voucher.id,
                VoucherRedemption.user_id == user_id,
                col(VoucherRedemption.revoked_at).is_(None),
            )
        )
    ).one()
    has_paid = (
        await session.exec(
            select(Order.id)
            .where(
                Order.user_id == user_id,
                col(Order.status).in_([*PAID_STATUSES, "refunded"]),
            )
            .limit(1)
        )
    ).first() is not None
    result = voucher_service.evaluate(
        rules,
        VoucherContext(
            lines=lines,
            shipping_cost=shipping_cost,
            now=utcnow(),
            customer_uses=uses,
            customer_has_paid_order=has_paid,
        ),
    )
    if not result.ok:
        raise _refused(result.reason or "VOUCHER_NOT_APPLICABLE")
    scoped = bool(rules.product_ids or rules.category_ids)
    eligible = {
        line.product_id
        for line in lines
        if not scoped
        or line.product_id in rules.product_ids
        or (line.category_id is not None and line.category_id in rules.category_ids)
    }
    return Discount(voucher, result.discount, result.shipping_discount, eligible)


async def _note_voucher_fail(session_factory_session: AsyncSession, user_id: uuid.UUID) -> None:
    session_factory_session.add(RateEvent(key=f"voucher:{user_id}"))
    await session_factory_session.commit()


def split_discount(
    discount: int, lines: list[tuple[uuid.UUID, int]], eligible: set[uuid.UUID]
) -> list[int]:
    """Each line's share of the order discount, for net revenue (A8). Sums exactly to `discount`."""
    shares = [0] * len(lines)
    idx = [n for n, (pid, _) in enumerate(lines) if pid in eligible] or list(range(len(lines)))
    base = sum(lines[n][1] for n in idx)
    left = discount
    for k, n in enumerate(idx):
        share = left if k == len(idx) - 1 else discount * lines[n][1] // max(base, 1)
        shares[n] = share
        left -= share
    return shares


# ---------------------------------------------------------------- quote


def _not_ready(cart: CartRead) -> AppError:
    if not cart.lines:
        return AppError("CART_EMPTY", "Keranjang Anda kosong.", 409)
    return AppError(
        "CART_CHANGED",
        "Ada barang yang stok atau statusnya berubah. Periksa keranjang Anda.",
        409,
        {
            "lines": [
                {"variant_id": str(line.variant_id), "status": line.status, "stock": line.stock}
                for line in cart.lines
                if line.status != "ok"
            ]
        },
    )


async def _voucher_lines(session: AsyncSession, cart: CartRead) -> list[VoucherLine]:
    found = await cart_service.load_variants(session, [line.variant_id for line in cart.lines])
    out: list[VoucherLine] = []
    for line in cart.lines:
        s = found.get(line.variant_id)
        product = s.product if s else None
        out.append(
            VoucherLine(
                product_id=product.id if product else uuid.UUID(int=0),
                category_id=product.category_id if product else None,
                line_total=line.line_total,
            )
        )
    return out


async def quote(
    session: AsyncSession,
    storage: ObjectStorage,
    provider: ShippingProvider,
    user: User,
    body: QuoteIn,
) -> QuoteRead:
    """The summary box (R13 step 4). Nothing is reserved; checkout re-checks everything."""
    user_id = user.id  # a rollback below expires `user`
    cart = await cart_service.read(session, storage, user.id)
    shipping_cost = 0
    if body.district_id and body.shipping:
        svc = await shipping_service.chosen(
            session, provider, body.district_id, cart.weight_grams, body.shipping
        )
        shipping_cost = svc.cost
    code = (body.voucher_code or "").strip().upper() or None
    discount = Discount(None, 0, 0, set())
    voucher_error: str | None = None
    if code:
        try:
            discount = await apply_voucher(
                session,
                user.id,
                code,
                await _voucher_lines(session, cart),
                shipping_cost,
                lock=False,
            )
        except AppError as err:
            if err.status_code != 422:
                raise
            voucher_error = err.code
            await session.rollback()
            await _note_voucher_fail(session, user_id)
    total = cart.subtotal - discount.discount + shipping_cost - discount.shipping_discount
    return QuoteRead(
        subtotal=cart.subtotal,
        discount=discount.discount,
        shipping_cost=shipping_cost,
        shipping_discount=discount.shipping_discount,
        total=total,
        voucher_code=code if discount.voucher else None,
        voucher_error=voucher_error,
    )


# ---------------------------------------------------------------- place order


async def _destination(
    session: AsyncSession, provider: ShippingProvider, user: User, body: CheckoutIn
) -> tuple[dict[str, str], AddressIn | None, tuple[str, str, str] | None]:
    if (body.address_id is None) == (body.address is None):
        raise AppError(
            "ADDRESS_REQUIRED",
            "Pilih alamat tersimpan atau isi alamat baru.",
            422,
            {"field": "address"},
        )
    if body.address_id:
        saved = await address_service.get_address(session, user.id, body.address_id)
        if not saved.district_id:
            raise AppError(
                "ADDRESS_INCOMPLETE",
                "Alamat ini belum punya kecamatan dari daftar. Ubah alamatnya dulu.",
                422,
                {"field": "address_id"},
            )
        return address_service.snapshot(saved), None, None
    assert body.address is not None
    province, city, district = await shipping_service.resolve_area(
        session, provider, body.address.province_id, body.address.city_id, body.address.district_id
    )
    names = (province.name, city.name, district.name)
    return address_service.snapshot(body.address, names), body.address, names


async def place_order(
    session: AsyncSession,
    storage: ObjectStorage,
    provider: ShippingProvider,
    gateway: PaymentGateway,
    user: User,
    body: CheckoutIn,
) -> CheckoutRead:
    user_id = user.id  # a rollback below expires `user`
    # Third-party lookups first (they're cached and commit on their own), locks after.
    cart = await cart_service.read(session, storage, user.id)
    short = any(line.status in ("reduced", "out_of_stock") for line in cart.lines)
    if short and (await payment_status.expire_due(session, gateway)).expired:
        # Stock was held by unpaid orders whose window had passed (D9 backstop, no worker).
        cart = await cart_service.read(session, storage, user.id)
    if not cart.ready:
        raise _not_ready(cart)
    ship_to, new_address, _ = await _destination(session, provider, user, body)
    service = await shipping_service.chosen(
        session, provider, ship_to["district_id"], cart.weight_grams, body.shipping
    )
    try:
        order = await _create(session, storage, provider, user, body, service, ship_to, new_address)
    except AppError as err:
        await session.rollback()
        if err.code != "OUT_OF_STOCK":
            if err.status_code == 422 and err.code.startswith("VOUCHER_"):
                await _note_voucher_fail(session, user_id)
            raise
        # Stock may be held by unpaid orders whose window has passed (D9 backstop, no worker).
        if not (await payment_status.expire_due(session, gateway)).expired:
            raise
        await session.refresh(user)
        order = await _create(session, storage, provider, user, body, service, ship_to, new_address)
    payment = await ensure_snap(session, gateway, order, user)
    return CheckoutRead(order=await customer_order(session, order), payment=payment)


async def _create(
    session: AsyncSession,
    storage: ObjectStorage,
    provider: ShippingProvider,
    user: User,
    body: CheckoutIn,
    service: ShippingService,
    ship_to: dict[str, str],
    new_address: AddressIn | None,
) -> Order:
    items = await cart_service.items_of(session, await cart_service.get_cart(session, user.id))
    if not items:
        raise AppError("CART_EMPTY", "Keranjang Anda kosong.", 409)
    # D9: lock every variant row in ID order, then read prices and stock under the lock.
    await stock_service.lock_variants(session, [i.variant_id for i in items])
    found = await cart_service.load_variants(session, [i.variant_id for i in items])
    snapshot = await cart_service.build(
        session, storage, [(i.variant_id, i.quantity, None) for i in items]
    )
    if not snapshot.ready:
        raise _not_ready(snapshot)
    lines = [(found[i.variant_id], i.quantity) for i in items]

    subtotal = sum(s.variant.price * q for s, q in lines)
    weight = sum(s.variant.weight_grams * q for s, q in lines)
    if weight != snapshot.weight_grams:  # pragma: no cover - same rows, same lock
        raise AppError("CART_CHANGED", "Keranjang berubah. Coba lagi.", 409)
    voucher_lines = [
        VoucherLine(
            product_id=s.variant.product_id,
            category_id=s.product.category_id if s.product else None,
            line_total=s.variant.price * q,
        )
        for s, q in lines
    ]
    discount = await apply_voucher(
        session, user.id, body.voucher_code, voucher_lines, service.cost, lock=True
    )
    total = subtotal - discount.discount + service.cost - discount.shipping_discount
    if total < 1:
        raise AppError("ORDER_TOTAL_ZERO", "Total pesanan harus lebih dari Rp 0.", 422)

    now = utcnow()
    order = Order(
        number=await order_service.new_order_number(session, now),
        user_id=user.id,
        subtotal=subtotal,
        discount=discount.discount,
        shipping_cost=service.cost,
        shipping_discount=discount.shipping_discount,
        total=total,
        voucher_id=discount.voucher.id if discount.voucher else None,
        voucher_code=discount.voucher.code if discount.voucher else None,
        shipping_address=ship_to,
        shipping_tier=body.shipping.tier,
        courier_code=service.courier_code,
        courier_service=service.service_code,
        courier_service_name=service.service_name[:80],
        shipping_etd=service.etd[:20],
        weight_grams=weight,
        customer_note=body.note,
        expires_at=now + timedelta(hours=get_settings().payment_window_hours),
        **attribution_service.columns(body.attribution, now),
    )
    session.add(order)
    await session.flush()
    await stock_service.apply(
        session,
        [StockChange(s.variant.id, -q) for s, q in lines],
        "reserve",
        user_id=user.id,
        order_id=order.id,
        note=order.number,
    )
    shares = split_discount(
        discount.discount,
        [(s.variant.product_id, s.variant.price * q) for s, q in lines],
        discount.eligible,
    )
    for (s, q), share in zip(lines, shares, strict=True):
        v = s.variant
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=v.product_id,
                variant_id=v.id,
                category_id=s.product.category_id if s.product else None,
                product_name=s.product.name if s.product else "",
                variant_name=v.name,
                sku=v.sku,
                unit_price=v.price,
                quantity=q,
                line_total=v.price * q,
                discount_share=share,
                weight_grams=v.weight_grams,
            )
        )
    session.add(
        OrderStatusHistory(
            order_id=order.id, to_status="pending_payment", source="customer", user_id=user.id
        )
    )
    if discount.voucher:
        discount.voucher.used_count += 1
        discount.voucher.updated_at = now
        session.add(
            VoucherRedemption(
                voucher_id=discount.voucher.id,
                user_id=user.id,
                order_id=order.id,
                discount_amount=discount.discount + discount.shipping_discount,
            )
        )
    if new_address and body.save_address:
        await address_service.create(session, provider, user.id, new_address)
    await cart_service.clear(session, user.id)
    await session.commit()
    return order


# ---------------------------------------------------------------- Snap


def snap_payload(
    order: Order, items: list[OrderItem], user: User, minutes: int
) -> dict[str, object]:
    """Snap's `item_details` must add up to `gross_amount` exactly (D16)."""
    details: list[dict[str, object]] = [
        {
            "id": i.sku[:50],
            "name": f"{i.product_name} {i.variant_name}".strip()[:50],
            "price": i.unit_price,
            "quantity": i.quantity,
        }
        for i in items
    ]
    if order.shipping_cost:
        details.append(
            {"id": "SHIPPING", "name": "Ongkos kirim", "price": order.shipping_cost, "quantity": 1}
        )
    cut = order.discount + order.shipping_discount
    if cut:
        details.append(
            {
                "id": "DISCOUNT",
                "name": f"Voucher {order.voucher_code or ''}".strip()[:50],
                "price": -cut,
                "quantity": 1,
            }
        )
    assert sum(int(d["price"]) * int(d["quantity"]) for d in details) == order.total  # pyright: ignore[reportArgumentType]
    addr = order.shipping_address
    shipping_address = {
        "first_name": addr.get("recipient", "")[:50],
        "phone": addr.get("phone", ""),
        "address": addr.get("street", "")[:200],
        "city": addr.get("city", ""),
        "postal_code": addr.get("postal_code", ""),
        "country_code": "IDN",
    }
    return {
        "transaction_details": {"order_id": order.number, "gross_amount": order.total},
        "item_details": details,
        "customer_details": {
            "first_name": addr.get("recipient", "")[:50],
            "email": user.email,
            "phone": addr.get("phone", ""),
            "shipping_address": shipping_address,
        },
        "enabled_payments": ENABLED_PAYMENTS,
        "credit_card": {"secure": True},  # D8: always 3DS
        "expiry": {"unit": "minute", "duration": minutes},
        "callbacks": {"finish": f"{get_settings().app_url}/checkout/bayar/{order.id}"},
    }


async def ensure_snap(
    session: AsyncSession, gateway: PaymentGateway, order: Order, user: User
) -> PaymentSession:
    """The Snap token for a pending order, created once. Missing if Midtrans is down."""
    if order.status == "pending_payment" and order.snap_token is None:
        remaining = int(((order.expires_at or utcnow()) - utcnow()).total_seconds() // 60)
        if remaining >= 1:
            try:
                snap = await gateway.create_snap(
                    snap_payload(
                        order, await order_service.order_items(session, order.id), user, remaining
                    )
                )
            except PaymentUnavailableError:
                snap = None
            if snap:
                locked = await order_service.get_order(session, order.id, lock=True)
                if locked.snap_token is None:
                    locked.snap_token, locked.snap_redirect_url = snap.token, snap.redirect_url
                await session.commit()
                order = locked
    pending = order.status == "pending_payment"
    return PaymentSession(
        order_id=order.id,
        snap_token=order.snap_token if pending else None,
        snap_js_url=gateway.snap_js_url,
        client_key=gateway.client_key,
        redirect_url=order.snap_redirect_url if pending else None,
    )


# ---------------------------------------------------------------- customer's orders


async def get_own_order(session: AsyncSession, user_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    order = await session.get(Order, order_id)
    if order is None or order.user_id != user_id:
        raise AppError("NOT_FOUND", "Pesanan tidak ditemukan.", 404)
    return order


async def customer_order(session: AsyncSession, order: Order) -> CustomerOrderRead:
    items = await order_service.order_items(session, order.id)
    history = (
        await session.exec(
            select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id == order.id)
            .order_by(col(OrderStatusHistory.created_at), col(OrderStatusHistory.id))
        )
    ).all()
    return CustomerOrderRead(
        **order.model_dump(
            include={
                "id",
                "number",
                "subtotal",
                "discount",
                "shipping_cost",
                "shipping_discount",
                "total",
                "voucher_code",
                "shipping_tier",
                "courier_code",
                "courier_service",
                "courier_service_name",
                "shipping_etd",
                "payment_method",
                "resi",
                "created_at",
                "expires_at",
                "paid_at",
                "shipped_at",
                "delivered_at",
                "completed_at",
                "cancelled_at",
                "refunded_at",
            }
        ),
        status=order.status,  # pyright: ignore[reportArgumentType]
        shipping_address={k: str(v) for k, v in order.shipping_address.items()},
        items=[CustomerOrderItem.model_validate(i) for i in items],
        timeline=[CustomerStatusEvent.model_validate(h) for h in history],
    )


# ---------------------------------------------------------------- order history (P10)

ORDER_GROUPS: dict[OrderGroup, tuple[OrderStatus, ...]] = {
    "unpaid": ("pending_payment",),
    "processing": ("paid", "processing"),
    "shipped": ("shipped",),
    "done": ("delivered", "completed"),
    "cancelled": ("cancelled", "expired", "refunded"),
}
OVERDUE_PER_VISIT = 5
"""How many overdue unpaid orders one history visit settles (each may ask Midtrans)."""


async def settle_my_overdue(
    session: AsyncSession, gateway: PaymentGateway, user_id: uuid.UUID
) -> None:
    """Without a worker (Render) an unpaid order can outlive its window: settle mine now (D9)."""
    overdue = (
        await session.exec(
            select(Order.id)
            .where(
                Order.user_id == user_id,
                Order.status == "pending_payment",
                col(Order.expires_at) < utcnow(),
            )
            .order_by(col(Order.expires_at))
            .limit(OVERDUE_PER_VISIT)
        )
    ).all()
    for order_id in overdue:
        await payment_status.settle_overdue(session, gateway, order_id)


async def list_own_orders(
    session: AsyncSession, user_id: uuid.UUID, page: PageParams, group: OrderGroup = "all"
) -> tuple[list[CustomerOrderListItem], int]:
    """My orders, newest first. Only ever the caller's own (R12)."""
    where: list[ColumnElement[bool]] = [col(Order.user_id) == user_id]
    if group != "all":
        where.append(col(Order.status).in_(ORDER_GROUPS[group]))
    total = int((await session.exec(select(func.count()).select_from(Order).where(*where))).one())
    orders = (
        await session.exec(
            select(Order)
            .where(*where)
            .order_by(col(Order.created_at).desc(), col(Order.id).desc())
            .offset(page.offset)
            .limit(page.page_size)
        )
    ).all()
    lines: dict[uuid.UUID, list[OrderItem]] = {o.id: [] for o in orders}
    if orders:
        for item in (
            await session.exec(
                select(OrderItem)
                .where(col(OrderItem.order_id).in_(list(lines)))
                .order_by(col(OrderItem.id))
            )
        ).all():
            lines[item.order_id].append(item)
    return [
        CustomerOrderListItem(
            id=o.id,
            number=o.number,
            status=o.status,  # pyright: ignore[reportArgumentType]
            item_count=sum(i.quantity for i in lines[o.id]),
            first_item=lines[o.id][0].product_name if lines[o.id] else "",
            other_items=max(len(lines[o.id]) - 1, 0),
            total=o.total,
            courier_service_name=o.courier_service_name,
            courier_code=o.courier_code,
            resi=o.resi,
            created_at=o.created_at,
            expires_at=o.expires_at,
        )
        for o in orders
    ], total
