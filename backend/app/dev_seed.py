"""Demo data for local development: `uv run python -m app.dev_seed`.

Fills a fresh local database with a catalog, customers, a few months of
orders, payments and vouchers, so the admin and reports have something to
show. Checkout (M4) makes real orders on top. It refuses to run in
production and does nothing if products already exist.
"""

import asyncio
import random
import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import select

from app.core.config import get_settings
from app.core.db import SessionFactory
from app.core.ids import new_id
from app.models.auth import User
from app.models.catalog import Category, Product, ProductVariant
from app.models.orders import (
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Payment,
    PaymentNotification,
)
from app.models.vouchers import Voucher
from app.services import orders as order_service
from app.services import stock
from app.services.content import get_settings_row
from app.services.stock import StockChange

CATALOG = [
    (
        "Makanan Anjing",
        "dog",
        [
            ("Biskuit Ayam Renyah", "Guk", [("200 g", 45_000, 40), ("1 kg", 180_000, 12)]),
            ("Dendeng Sapi Mini", "Guk", [("100 g", 38_000, 25)]),
            ("Kibble Anak Anjing", "Royal Paw", [("1,5 kg", 210_000, 8), ("4 kg", 520_000, 3)]),
        ],
    ),
    (
        "Makanan Kucing",
        "cat",
        [
            ("Tuna Lembut Pouch", "Meong", [("85 g", 12_000, 120)]),
            ("Camilan Salmon Stik", "Meong", [("50 g", 22_000, 4)]),
            ("Kibble Kucing Dewasa", "Royal Paw", [("1 kg", 165_000, 20)]),
        ],
    ),
    (
        "Perlengkapan",
        "both",
        [
            ("Mangkuk Keramik Anti Tumpah", None, [("Kecil", 75_000, 15), ("Besar", 95_000, 10)]),
            ("Mainan Tali Simpul", None, [("Default", 30_000, 2)]),
        ],
    ),
]
# The client's real ship-from address (requirements §12 Q1). `district_id` is the
# fake provider's Cakung; production needs KiriminAja's id for Cakung, set in A11.
STORE_ORIGIN = {
    "province": "DKI Jakarta",
    "city": "Jakarta Timur",
    "district": "Cakung",
    "district_id": "2110",
    "postal_code": "13960",
    "street": "Perum Metland Menteng Tahap 1, Jl. Menteng Kejora 6 Blok C3 No. 19, Ujung Menteng",
}
CUSTOMERS = [
    "budi@example.com",
    "sari@example.com",
    "andi@example.com",
    "rina@example.com",
    "dewi@example.com",
]


async def main() -> None:
    if get_settings().is_production:
        raise SystemExit("dev_seed refuses to run in production")
    rng = random.Random(42)  # noqa: S311 (repeatable demo data, not security)
    async with SessionFactory() as s:
        if (await s.exec(select(Product.id))).first():
            print("products already exist; nothing to do")
            return
        variants: list[tuple[Product, ProductVariant, uuid.UUID]] = []
        for cat_name, pet, products in CATALOG:
            cat = Category(name=cat_name, slug=cat_name.lower().replace(" ", "-"), pet_type=pet)
            s.add(cat)
            await s.flush()
            for name, brand, vs in products:
                p = Product(
                    name=name,
                    slug=name.lower().replace(" ", "-").replace(",", ""),
                    brand=brand,
                    category_id=cat.id,
                    pet_type=pet,
                    is_active=True,
                    short_description=f"{name} pilihan untuk sahabat berbulu.",
                    description=f"<p>{name} dibuat dari bahan pilihan.</p>",
                    tags=[pet, "pilihan"],
                )
                s.add(p)
                await s.flush()
                for i, (vname, price, qty) in enumerate(vs):
                    v = ProductVariant(
                        product_id=p.id,
                        sku=f"{p.slug[:10].upper()}-{i + 1}",
                        name=vname,
                        price=price,
                        compare_at_price=price + 10_000 if i == 0 else None,
                        weight_grams=250 * (i + 1),
                        stock=0,
                        position=i,
                    )
                    s.add(v)
                    await s.flush()
                    await stock.apply(s, [StockChange(v.id, qty + 30)], "restock", note="Seed")
                    variants.append((p, v, cat.id))
        s.add(
            Voucher(
                code="HEMAT10",
                name="Hemat 10%",
                type="percentage",
                value=10,
                max_discount=25_000,
                min_subtotal=100_000,
                usage_limit=100,
            )
        )
        s.add(
            Voucher(
                code="ONGKIR",
                name="Gratis ongkir",
                type="free_shipping",
                value=0,
                max_discount=20_000,
            )
        )
        users: list[User] = []
        for email in CUSTOMERS:
            u = (await s.exec(select(User).where(User.email == email))).first() or User(
                email=email, name=email.split("@")[0].title()
            )
            s.add(u)
            users.append(u)
        await s.flush()
        row = await get_settings_row(s)
        if not row.data.get("origin", {}).get("district_id"):
            row.data = {**row.data, "origin": STORE_ORIGIN}
            s.add(row)

        now = datetime.now(UTC)
        for _ in range(40):
            user = rng.choice(users)
            lines = rng.sample(variants, k=rng.randint(1, 3))
            qty = {v.id: rng.randint(1, 3) for _, v, _ in lines}
            created = now - timedelta(days=rng.randint(0, 40), hours=rng.randint(0, 23))
            subtotal = sum(v.price * qty[v.id] for _, v, _ in lines)
            order = Order(
                number=await order_service.new_order_number(s, created),
                user_id=user.id,
                subtotal=subtotal,
                shipping_cost=18_000,
                total=subtotal + 18_000,
                shipping_address={
                    "recipient": user.name,
                    "phone": "+6281234567890",
                    "province": "Jawa Barat",
                    "city": "Bekasi",
                    "district": "Bekasi Barat",
                    "postal_code": "17134",
                    "street": "Jl. Mawar No. 1",
                },
                shipping_tier="regular",
                courier_code="jne",
                courier_service="REG",
                weight_grams=sum(v.weight_grams * qty[v.id] for _, v, _ in lines),
                payment_method=rng.choice(["qris", "bca_va", "credit_card"]),
            )
            order.created_at = created
            s.add(order)
            await s.flush()
            await stock.apply(
                s,
                [StockChange(v.id, -qty[v.id]) for _, v, _ in lines],
                "reserve",
                order_id=order.id,
            )
            for p, v, cat_id in lines:
                s.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=p.id,
                        variant_id=v.id,
                        category_id=cat_id,
                        product_name=p.name,
                        variant_name=v.name,
                        sku=v.sku,
                        unit_price=v.price,
                        quantity=qty[v.id],
                        line_total=v.price * qty[v.id],
                        weight_grams=v.weight_grams,
                    )
                )
            s.add(
                OrderStatusHistory(
                    order_id=order.id,
                    to_status="pending_payment",
                    source="customer",
                    created_at=created,
                )
            )
            await s.flush()
            roll = rng.random()
            if roll < 0.1:
                continue  # still waiting for payment
            if roll < 0.18:
                await order_service.release_order(
                    s, order, "expired", source="system", user_id=None, note="Seed"
                )
                continue
            paid_at = created + timedelta(minutes=rng.randint(2, 50))
            await order_service.apply_paid(s, order, method=order.payment_method, at=paid_at)
            s.add(
                Payment(
                    order_id=order.id,
                    method=order.payment_method,
                    status="settlement",
                    gross_amount=order.total,
                    transaction_id=str(new_id()),
                    paid_at=paid_at,
                    created_at=created,
                )
            )
            s.add(
                PaymentNotification(
                    order_id=order.id,
                    order_number=order.number,
                    transaction_status="settlement",
                    signature_valid=True,
                    status_api_checked=True,
                    result="applied",
                    payload={"order_id": order.number, "transaction_status": "settlement"},
                    received_at=paid_at,
                )
            )
            steps: list[list[OrderStatus]] = [
                [],
                ["processing"],
                ["processing", "shipped"],
                ["processing", "shipped", "delivered", "completed"],
            ]
            for to in rng.choice(steps):
                if to == "shipped":
                    order.resi = f"JNE{rng.randint(10**9, 10**10 - 1)}"
                await order_service._move(s, order, to, source="admin", user_id=None, note="Seed")  # pyright: ignore[reportPrivateUsage]
        s.add(
            PaymentNotification(
                order_number="PSH-000000-FAKE",
                transaction_status="settlement",
                signature_valid=False,
                result="invalid_signature",
                payload={"order_id": "PSH-000000-FAKE"},
            )
        )
        await s.commit()
        print(f"seeded {len(variants)} variants, {len(users)} customers, 40 orders, 2 vouchers")


if __name__ == "__main__":
    asyncio.run(main())
