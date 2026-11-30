"""Test helpers: seed RBAC from the migration, make users and tokens."""

import importlib.util
import uuid
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import sqlalchemy as sa
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.bootstrap import ensure_superadmin
from app.core.config import Settings
from app.core.security import create_access_token
from app.models.auth import Role, User, UserRole
from app.models.catalog import Product, ProductVariant
from app.models.orders import Order, OrderItem, OrderStatusHistory, Payment
from app.models.rbac import MenuNode, Permission, RolePermission
from app.models.vouchers import Voucher, VoucherRedemption
from app.services import orders as order_service
from app.services import stock
from app.services.stock import StockChange

OWNER = "owner@toko.id"
_VERSIONS = Path(__file__).parents[1] / "alembic" / "versions"


def _migration(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"migration_{name}", _VERSIONS / name)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_SEED = _migration("20261104_0004_rbac.py")
# Later migrations that add a report node next to Penjualan, in order.
_REPORT_NODES = [
    _migration(name)
    for name in ("20261124_0018_order_attribution.py", "20261124_0019_search_log.py")
]


def _admin_menu() -> list[Any]:
    """0004's admin menu plus report nodes later migrations add under Laporan (0018, 0019)."""
    out: list[Any] = []
    for t, u, icon, children in _SEED.ADMIN_MENU:
        for m in _REPORT_NODES:
            if children and any(c[1] == m.SIBLING_URL for c in children):
                children = [*children, (*m.REPORT_NODE, None, None)]
        out.append((t, u, icon, children))
    return out


# Later migrations that add admin menu nodes: (SIBLING_URL, ADMIN_NODES) each.
_LATER_NODES = [
    _migration("20261124_0022_data_retention.py"),
    _migration("20261124_0023_marketplace_pricing.py"),
    _migration("20261124_0024_marketplace_channels.py"),
    _migration("20261125_0027_push_notifications.py"),
]
_PUSH = _LATER_NODES[-1]
_BELANJA = _migration("20261130_0028_single_belanja.py")  # D48: one shop page


async def seed_rbac(session: AsyncSession) -> None:
    """Same permissions and admin menu as the migrations (tables are create_all'd in tests)."""
    if (await session.exec(select(Permission))).first():
        return
    for code, label, position in _SEED.PERMISSIONS:
        session.add(Permission(code=code, label=label, position=position))

    def add(menu_key: str, items: list[Any], parent: uuid.UUID | None = None) -> None:
        for position, (text, url, icon, children) in enumerate(items):
            node = MenuNode(
                id=uuid.uuid7(),
                menu_key=menu_key,
                parent_id=parent,
                position=position,
                text=text,
                url=url,
                icon=icon,
                is_parent=children is not None,
                permission_key=_SEED._section(url) if menu_key == "admin" else None,
            )
            session.add(node)
            if children is not None:
                add(menu_key, children, node.id)

    add("admin", _admin_menu())
    add("header", _SEED.HEADER_MENU)
    add("footer", _SEED.FOOTER_MENU)
    await session.flush()
    for sql, params in _BELANJA.UPGRADE:
        await session.exec(sa.text(sql).bindparams(**params))  # type: ignore[call-overload]
    for module in _LATER_NODES:
        await _add_later_nodes(
            session,
            module.SIBLING_URL,
            module.ADMIN_NODES,
            getattr(module, "BEFORE_GROUP_OF", None),
        )
    await _add_later_nodes(session, None, _PUSH.SELF_NODES)  # 0027: A23 at the top level
    await session.commit()


async def _add_later_nodes(
    session: AsyncSession,
    sibling_url: str | None,
    nodes: list[Any],
    before_group_of: str | None = None,
) -> None:
    """What migrations 0015+ do: append nodes to the group that holds `sibling_url` (top level
    when None). A node is (text, url, icon, permission_key) or, for a group, the same plus a
    list of child nodes."""
    parent: uuid.UUID | None = None
    if sibling_url is not None:
        sibling = (
            await session.exec(
                select(MenuNode).where(MenuNode.menu_key == "admin", MenuNode.url == sibling_url)
            )
        ).first()
        parent = sibling.parent_id if sibling else None
    at: int | None = None
    if before_group_of is not None:
        child = (
            await session.exec(
                select(MenuNode).where(
                    MenuNode.menu_key == "admin", MenuNode.url == before_group_of
                )
            )
        ).first()
        group = await session.get(MenuNode, child.parent_id) if child and child.parent_id else None
        if group is not None and group.parent_id is None:
            at = group.position
            later = (
                await session.exec(
                    select(MenuNode).where(
                        MenuNode.menu_key == "admin",
                        col(MenuNode.parent_id).is_(None),
                        col(MenuNode.position) >= at,
                    )
                )
            ).all()
            for n in later:
                n.position += len(nodes)
            await session.flush()
    await _append_nodes(session, parent, nodes, at)


async def _append_nodes(
    session: AsyncSession, parent: uuid.UUID | None, nodes: list[Any], at: int | None = None
) -> None:
    siblings = (
        await session.exec(
            select(MenuNode.position).where(
                MenuNode.menu_key == "admin",
                col(MenuNode.parent_id).is_not_distinct_from(parent),
            )
        )
    ).all()
    pos = at if at is not None else max(siblings, default=-1) + 1
    for i, (text, url, icon, key, *children) in enumerate(nodes):
        node = MenuNode(
            id=uuid.uuid7(),
            menu_key="admin",
            parent_id=parent,
            position=pos + i,
            text=text,
            url=url,
            icon=icon,
            is_parent=bool(children),
            permission_key=key,
        )
        session.add(node)
        await session.flush()
        if children:
            await _append_nodes(session, node.id, children[0])


def bearer(user: User, scope: str = "admin") -> dict[str, str]:
    """An admin-scope session by default: most callers test admin routes (D25)."""
    return {"Authorization": f"Bearer {create_access_token(user.id, scope=scope)}"}


async def superadmin(session: AsyncSession) -> User:
    await seed_rbac(session)
    user = await ensure_superadmin(session, Settings(app_env="test", superadmin_email=OWNER))  # pyright: ignore[reportCallIssue]
    assert user is not None
    await session.refresh(user)
    return user


async def customer(session: AsyncSession, email: str = "pelanggan@example.com") -> User:
    user = User(email=email)
    session.add(user)
    await session.commit()
    return user


async def staff(
    session: AsyncSession,
    grants: dict[str, list[str]] | None = None,
    email: str = "gudang@toko.id",
    status: str = "active",
) -> User:
    """A staff member with one role granting `{section: [actions]}` on its admin nodes."""
    await seed_rbac(session)
    role = Role(name=f"role-{uuid.uuid4().hex[:8]}")
    user = User(email=email, name="Staf", staff_status=status)
    session.add_all([role, user])
    await session.flush()
    session.add(UserRole(user_id=user.id, role_id=role.id))
    for section, actions in (grants or {}).items():
        nodes = (
            await session.exec(
                select(MenuNode.id).where(
                    MenuNode.menu_key == "admin",
                    MenuNode.permission_key == section,
                    col(MenuNode.is_parent).is_(False),
                )
            )
        ).all()
        for node_id in nodes:
            for action in {*actions, "list"}:
                session.add(
                    RolePermission(role_id=role.id, menu_node_id=node_id, permission_code=action)
                )
    await session.commit()
    return user


async def admin_node_ids(session: AsyncSession, section: str) -> list[uuid.UUID]:
    return list(
        (
            await session.exec(
                select(MenuNode.id).where(
                    MenuNode.menu_key == "admin", MenuNode.permission_key == section
                )
            )
        ).all()
    )


# ---------------------------------------------------------------- catalog + orders


async def product(
    session: AsyncSession,
    name: str = "Biskuit Ayam",
    variants: list[tuple[str, int, int]] | None = None,
    category_id: uuid.UUID | None = None,
) -> tuple[Product, list[ProductVariant]]:
    """A product with `(sku, price, stock)` variants, opening stock as movements."""

    p = Product(
        name=name,
        slug=f"{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:6]}",
        is_active=True,
        category_id=category_id,
        pet_type="dog",
    )
    session.add(p)
    await session.flush()
    rows: list[tuple[ProductVariant, int]] = []
    for i, (sku, price, qty) in enumerate(
        variants or [("SKU-" + uuid.uuid4().hex[:6], 50_000, 10)]
    ):
        v = ProductVariant(
            product_id=p.id, sku=sku, name=f"V{i}", price=price, weight_grams=250, stock=0
        )
        session.add(v)
        rows.append((v, qty))
    await session.flush()
    await stock.apply(session, [StockChange(v.id, q) for v, q in rows if q], "restock", note="seed")
    await session.commit()
    return p, [v for v, _ in rows]


async def place_order(
    session: AsyncSession,
    user: User,
    lines: list[tuple[ProductVariant, int]],
    *,
    shipping_cost: int = 20_000,
    discount: int = 0,
    voucher: Voucher | None = None,
    payment_method: str | None = None,
    attribution: dict[str, Any] | None = None,
) -> Order:
    """What checkout (M4) will do: reserve stock, snapshot items, total, redeem voucher."""

    subtotal = sum(v.price * q for v, q in lines)
    order = Order(
        number=await order_service.new_order_number(session),
        user_id=user.id,
        subtotal=subtotal,
        discount=discount,
        shipping_cost=shipping_cost,
        total=subtotal - discount + shipping_cost,
        voucher_id=voucher.id if voucher else None,
        voucher_code=voucher.code if voucher else None,
        shipping_address={
            "recipient": "Budi",
            "phone": "+628123",
            "city": "Bekasi",
            "district": "Bekasi Barat",
            "postal_code": "17134",
            "street": "Jl. Mawar 1",
        },
        shipping_tier="regular",
        courier_code="jne",
        courier_service="REG",
        weight_grams=sum(v.weight_grams * q for v, q in lines),
        payment_method=payment_method,
        **(attribution or {}),
    )
    session.add(order)
    await session.flush()
    await stock.apply(
        session,
        [StockChange(v.id, -q) for v, q in lines],
        "reserve",
        order_id=order.id,
        note="checkout",
    )
    left = discount
    for n, (v, q) in enumerate(lines):
        p = await session.get(Product, v.product_id)
        line_total = v.price * q
        share = left if n == len(lines) - 1 else discount * line_total // max(subtotal, 1)
        left -= share
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=v.product_id,
                variant_id=v.id,
                category_id=p.category_id if p else None,
                product_name=p.name if p else "?",
                variant_name=v.name,
                sku=v.sku,
                unit_price=v.price,
                quantity=q,
                line_total=line_total,
                discount_share=share,
                weight_grams=v.weight_grams,
            )
        )
    session.add(
        OrderStatusHistory(order_id=order.id, to_status="pending_payment", source="customer")
    )
    if voucher:
        voucher.used_count += 1
        session.add(
            VoucherRedemption(
                voucher_id=voucher.id, user_id=user.id, order_id=order.id, discount_amount=discount
            )
        )
    await session.commit()
    return order


async def pay(
    session: AsyncSession, order: Order, method: str = "qris", at: datetime | None = None
) -> Order:
    order = await order_service.get_order(session, order.id, lock=True)
    await order_service.apply_paid(session, order, method=method, at=at)
    session.add(
        Payment(
            order_id=order.id,
            method=method,
            status="settlement",
            gross_amount=order.total,
            transaction_id=uuid.uuid4().hex,
            paid_at=order.paid_at,
        )
    )
    await session.commit()
    return order


# ---------------------------------------------------------------- checkout (M4)

ORIGIN_DISTRICT = "2096"  # Kebayoran Baru in the fake provider
NEW_ADDRESS = {
    "recipient": "Budi Santoso",
    "phone": "+6281234567890",
    "province_id": "6",
    "city_id": "152",
    "district_id": "2097",
    "postal_code": "12810",
    "street": "Jl. Tebet Raya 10",
    "notes": "Pagar hijau",
}
REGULAR = {"tier": "regular", "courier_code": "jne", "service_code": "REG23"}


async def set_origin(session: AsyncSession, district_id: str = ORIGIN_DISTRICT) -> None:
    from app.services.content import get_settings_row

    row = await get_settings_row(session)
    data = dict(row.data)
    data["origin"] = {**data.get("origin", {}), "district_id": district_id}
    row.data = data
    session.add(row)
    await session.commit()


async def fill_cart(
    client: Any, user: User, lines: list[tuple[ProductVariant, int]]
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    for v, q in lines:
        res = await client.post(
            "/api/v1/cart/items",
            json={"variant_id": str(v.id), "quantity": q},
            headers=bearer(user, "shop"),
        )
        assert res.status_code == 200, res.text
        body = res.json()
    return body
