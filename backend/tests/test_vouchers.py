"""Vouchers (R14, A7): the rule engine (pure) and the admin API."""

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.vouchers import VoucherRedemption
from app.services.vouchers import CartLine, VoucherContext, VoucherRules, evaluate
from tests.factories import bearer, customer, staff, superadmin

NOW = datetime(2026, 11, 4, 12, tzinfo=UTC)
P1, P2, CAT = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def rules(**kw: object) -> VoucherRules:
    base: dict[str, object] = {
        "type": "percentage",
        "value": 10,
        "max_discount": 50_000,
        "min_subtotal": 0,
        "starts_at": None,
        "ends_at": None,
        "usage_limit": None,
        "per_customer_limit": 1,
        "first_order_only": False,
        "is_active": True,
        "used_count": 0,
    }
    base.update(kw)
    return VoucherRules(**base)  # type: ignore[arg-type]


def ctx(
    *lines: tuple[uuid.UUID, uuid.UUID | None, int], shipping: int = 20_000, **kw: object
) -> VoucherContext:
    return VoucherContext(
        lines=[CartLine(p, c, t) for p, c, t in lines],
        shipping_cost=shipping,
        now=NOW,
        **kw,  # type: ignore[arg-type]
    )


CART = ((P1, CAT, 200_000), (P2, None, 100_000))


@pytest.mark.parametrize(
    ("kw", "context_kw", "reason"),
    [
        ({"is_active": False}, {}, "VOUCHER_INACTIVE"),
        ({"starts_at": NOW + timedelta(hours=1)}, {}, "VOUCHER_NOT_STARTED"),
        ({"ends_at": NOW}, {}, "VOUCHER_EXPIRED"),
        ({"usage_limit": 5, "used_count": 5}, {}, "VOUCHER_USED_UP"),
        ({"per_customer_limit": 1}, {"customer_uses": 1}, "VOUCHER_LIMIT_REACHED"),
        ({"first_order_only": True}, {"customer_has_paid_order": True}, "VOUCHER_FIRST_ORDER_ONLY"),
        ({"min_subtotal": 300_001}, {}, "VOUCHER_MIN_SUBTOTAL"),
        ({"product_ids": {uuid.uuid4()}}, {}, "VOUCHER_NOT_APPLICABLE"),
    ],
)
def test_each_rule_refuses(
    kw: dict[str, object], context_kw: dict[str, bool | int], reason: str
) -> None:
    result = evaluate(rules(**kw), ctx(*CART, **context_kw))
    assert (result.ok, result.reason) == (False, reason)


def test_percentage_is_capped_and_floored() -> None:
    assert evaluate(rules(value=10), ctx(*CART)).discount == 30_000
    assert evaluate(rules(value=50, max_discount=100_000), ctx(*CART)).discount == 100_000
    assert evaluate(rules(value=33, max_discount=None), ctx((P1, None, 1_001))).discount == 330


def test_fixed_never_exceeds_eligible_amount() -> None:
    assert evaluate(rules(type="fixed", value=25_000), ctx(*CART)).discount == 25_000
    assert evaluate(rules(type="fixed", value=500_000), ctx(*CART)).discount == 300_000


def test_free_shipping_is_capped_at_shipping_and_max() -> None:
    r = evaluate(rules(type="free_shipping", max_discount=15_000), ctx(*CART, shipping=20_000))
    assert (r.discount, r.shipping_discount) == (0, 15_000)
    r = evaluate(rules(type="free_shipping", max_discount=50_000), ctx(*CART, shipping=20_000))
    assert r.shipping_discount == 20_000


def test_scope_counts_only_matching_lines() -> None:
    by_product = evaluate(rules(value=10, product_ids={P2}), ctx(*CART))
    assert by_product.discount == 10_000
    by_category = evaluate(rules(value=10, category_ids={CAT}), ctx(*CART))
    assert by_category.discount == 20_000
    # min_subtotal is on the whole cart, not just eligible lines
    assert evaluate(rules(value=10, product_ids={P2}, min_subtotal=250_000), ctx(*CART)).ok


def test_window_edges() -> None:
    assert evaluate(rules(starts_at=NOW), ctx(*CART)).ok
    assert not evaluate(rules(ends_at=NOW), ctx(*CART)).ok
    assert evaluate(rules(ends_at=NOW + timedelta(seconds=1)), ctx(*CART)).ok


# ---------------------------------------------------------------- admin API

API = "/api/v1/admin/vouchers"


def body(**kw: object) -> dict[str, object]:
    b: dict[str, object] = {
        "code": "hemat10",
        "name": "Hemat 10%",
        "type": "percentage",
        "value": 10,
        "max_discount": 50000,
        "min_subtotal": 100000,
    }
    b.update(kw)
    return b


@pytest.mark.db
async def test_create_validates_and_uppercases(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    r = await client.post(API, json=body(), headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["code"] == "HEMAT10" and r.json()["status"] == "active"
    assert (await client.post(API, json=body(), headers=h)).json()["error"]["code"] == "CODE_TAKEN"
    for bad in (
        body(code="X1", value=0),
        body(code="X2", value=101),
        body(code="X3", max_discount=None),
        body(code="X4", type="free_shipping", max_discount=None),
        body(code="X5", type="fixed", value=0, max_discount=None),
        body(code="X 6"),
        body(code="X7", starts_at="2026-12-01T00:00:00Z", ends_at="2026-11-01T00:00:00Z"),
    ):
        assert (await client.post(API, json=bad, headers=h)).status_code == 422, bad


@pytest.mark.db
async def test_status_filter(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    soon = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    past = (datetime.now(UTC) - timedelta(days=3)).isoformat()
    await client.post(API, json=body(code="NOW1"), headers=h)
    await client.post(API, json=body(code="LATER", starts_at=soon), headers=h)
    await client.post(API, json=body(code="GONE", ends_at=past), headers=h)
    off = (await client.post(API, json=body(code="OFF1"), headers=h)).json()
    await client.patch(f"{API}/{off['id']}/active", json={"is_active": False}, headers=h)

    async def codes(status: str) -> list[str]:
        return [
            v["code"]
            for v in (await client.get(f"{API}?status={status}", headers=h)).json()["items"]
        ]

    assert await codes("active") == ["NOW1"]
    assert await codes("scheduled") == ["LATER"]
    assert await codes("expired") == ["GONE"]
    assert await codes("inactive") == ["OFF1"]
    assert [v["code"] for v in (await client.get(f"{API}?q=lat", headers=h)).json()["items"]] == [
        "LATER"
    ]


@pytest.mark.db
async def test_scope_update_and_used_voucher_guards(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    cat = (await client.post("/api/v1/admin/categories", json={"name": "Treats"}, headers=h)).json()
    v = (await client.post(API, json=body(category_ids=[cat["id"]]), headers=h)).json()
    assert v["category_ids"] == [cat["id"]]
    bad_scope = await client.put(
        f"{API}/{v['id']}", json=body(product_ids=[str(uuid.uuid4())]), headers=h
    )
    assert bad_scope.status_code == 404

    buyer = await customer(session)
    session.add(
        VoucherRedemption(voucher_id=uuid.UUID(v["id"]), user_id=buyer.id, discount_amount=12_000)
    )
    await session.commit()
    rename = await client.put(f"{API}/{v['id']}", json=body(code="BARU"), headers=h)
    assert rename.json()["error"]["code"] == "VOUCHER_USED"
    assert (await client.delete(f"{API}/{v['id']}", headers=h)).json()["error"][
        "code"
    ] == "VOUCHER_USED"
    stats = (await client.get(f"{API}/{v['id']}/stats", headers=h)).json()
    assert (stats["uses"], stats["unique_customers"], stats["total_discount"]) == (1, 1, 12_000)
    off = await client.patch(f"{API}/{v['id']}/active", json={"is_active": False}, headers=h)
    assert off.json()["status"] == "inactive"


@pytest.mark.db
async def test_voucher_permissions(client: httpx.AsyncClient, session: AsyncSession) -> None:
    viewer = await staff(session, {"vouchers": ["view"]})
    h = bearer(viewer)
    assert (await client.get(API, headers=h)).status_code == 200
    assert (await client.post(API, json=body(), headers=h)).status_code == 403
