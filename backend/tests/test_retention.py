"""Data retention (R25, A20): warranty vs N, SUPERADMIN only, logged, the purge job."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.models.activity import AdminActivity
from app.models.catalog import Product, StockMovement
from app.models.orders import Order, OrderItem, Payment, SalesEvent
from app.services import retention
from tests.factories import bearer, customer, pay, place_order, product, staff, superadmin

pytestmark = pytest.mark.db

API = "/api/v1/admin/settings/retention"


def test_cutoff_whole_calendar_years() -> None:
    assert retention.cutoff_for(datetime(2036, 11, 19, 3, tzinfo=UTC), 10) == datetime(
        2026, 11, 19, 3, tzinfo=UTC
    )
    assert retention.cutoff_for(datetime(2028, 2, 29, tzinfo=UTC), 1) == datetime(
        2027, 2, 28, tzinfo=UTC
    )


async def test_superadmin_only_and_logged(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    res = await client.get(API, headers=bearer(owner))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["years"] == 10 and body["min_years"] == 1
    assert body["due"]["orders"] == 0

    # Not an RBAC grant: staff with everything on every section still can't.
    clerk = await staff(session, {"products": ["list", "update"]})
    assert (await client.get(API, headers=bearer(clerk))).status_code == 403
    assert (await client.put(API, json={"years": 5}, headers=bearer(clerk))).status_code == 403

    res = await client.put(API, json={"years": 12}, headers=bearer(owner))
    assert res.status_code == 200 and res.json()["years"] == 12
    assert res.json()["updated_by_email"] == owner.email
    row = (
        await session.exec(
            select(AdminActivity).where(
                AdminActivity.entity == "data_retention", AdminActivity.method == "PUT"
            )
        )
    ).all()
    assert [(r.before, r.after, r.granted) for r in row if r.user_id == owner.id] == [
        ({"years": 10}, {"years": 12}, True)
    ]
    assert (await client.put(API, json={"years": 0}, headers=bearer(owner))).status_code == 422


async def test_warranty_and_years_guard_each_other(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    body = {
        "name": "Kandang Lipat",
        "pet_type": "dog",
        "warranty_months": 30,
        "variants": [{"sku": "KDG-1", "price": 450000, "weight_grams": 5000}],
    }
    res = await client.post("/api/v1/admin/products", json=body, headers=h)
    assert res.status_code == 201, res.text
    assert res.json()["warranty_months"] == 30
    pid = res.json()["id"]

    # N = 2 years (24 months) is shorter than a 30-month warranty: refused, with the product.
    res = await client.put(API, json={"years": 2}, headers=h)
    assert res.status_code == 422
    err = res.json()["error"]
    assert err["code"] == "RETENTION_BELOW_WARRANTY"
    assert err["details"]["min_years"] == 3 and err["details"]["product_name"] == "Kandang Lipat"
    assert (await client.get(API, headers=h)).json()["min_years"] == 3
    assert (await client.put(API, json={"years": 3}, headers=h)).status_code == 200

    # A warranty longer than N (3 years = 36 months) is refused on create and update.
    res = await client.patch(
        f"/api/v1/admin/products/{pid}", json={"warranty_months": 37}, headers=h
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "WARRANTY_EXCEEDS_RETENTION"
    res = await client.post(
        "/api/v1/admin/products",
        json={
            **body,
            "name": "Lain",
            "warranty_months": 48,
            "variants": [{"sku": "KDG-2", "price": 1, "weight_grams": 1}],
        },
        headers=h,
    )
    assert res.status_code == 422
    assert (
        await client.patch(f"/api/v1/admin/products/{pid}", json={"warranty_months": 36}, headers=h)
    ).status_code == 200

    # A deleted product no longer holds N up.
    assert (await client.delete(f"/api/v1/admin/products/{pid}", headers=h)).status_code == 204
    assert (await client.get(API, headers=h)).json()["min_years"] == 1


async def _age(session: AsyncSession, order: Order, when: datetime) -> None:
    order = await session.get(Order, order.id) or order
    order.created_at = order.updated_at = when
    for m in (
        await session.exec(select(StockMovement).where(StockMovement.order_id == order.id))
    ).all():
        m.created_at = when
    for e in (await session.exec(select(SalesEvent).where(SalesEvent.order_id == order.id))).all():
        e.time = when
    await session.commit()


async def test_purge_removes_only_old_final_data(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await superadmin(session)
    buyer = await customer(session)
    _, (v,) = await product(session, variants=[("RET-1", 20_000, 20)])
    now = datetime.now(UTC)
    old = now - timedelta(days=365 * 11)

    done_old = await pay(session, await place_order(session, buyer, [(v, 1)]))
    done_old.status = "completed"
    await session.commit()
    await _age(session, done_old, old)
    # Old but still open (shipped, never confirmed): kept, someone still has to act on it.
    open_old = await pay(session, await place_order(session, buyer, [(v, 1)]))
    open_old.status = "shipped"
    await session.commit()
    await _age(session, open_old, old)
    recent = await pay(session, await place_order(session, buyer, [(v, 1)]))

    res = await client.get(API, headers=bearer(owner))
    assert res.json()["due"]["orders"] == 1
    assert res.json()["due"]["sales_events"] == 2  # both old orders' events

    # Through the jobs endpoint, as Render's outside scheduler would call it.
    assert (await client.post("/api/v1/jobs/data-retention")).status_code == 503
    monkeypatch.setattr(get_settings(), "jobs_secret", "rahasia-job")
    res = await client.post(
        "/api/v1/jobs/data-retention", headers={"Authorization": "Bearer salah", "Origin": ""}
    )
    assert res.status_code == 401
    res = await client.post(
        "/api/v1/jobs/data-retention",
        headers={"Authorization": "Bearer rahasia-job", "Origin": ""},
    )
    assert res.status_code == 200, res.text
    removed = res.json()["removed"]
    assert removed["orders"] == 1 and removed["sales_events"] == 2

    ids = set((await session.exec(select(Order.id))).all())
    assert ids == {open_old.id, recent.id}
    assert not (
        await session.exec(select(OrderItem).where(OrderItem.order_id == done_old.id))
    ).all()
    assert not (await session.exec(select(Payment).where(Payment.order_id == done_old.id))).all()
    # Old movements gone, the variant's stock untouched.
    olds = (
        await session.exec(select(StockMovement).where(col(StockMovement.created_at) < now))
    ).all()
    assert all(m.created_at > now - timedelta(days=365) for m in olds)
    await session.refresh(v)
    assert v.stock == 17
    # The activity log isn't touched (D27), and the run is remembered.
    assert (await session.exec(select(AdminActivity))).first() is not None
    res = await client.get(API, headers=bearer(owner))
    assert res.json()["last_run_result"]["removed"]["orders"] == 1
    assert res.json()["due"]["orders"] == 0

    # Running again changes nothing.
    again = await retention.purge(session)
    assert not any(again["removed"].values())
    assert (await session.exec(select(Product))).first() is not None
