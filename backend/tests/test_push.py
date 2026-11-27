"""Push notifications (R27, D46, A23, A24) with a recording sender instead of pywebpush."""

import json
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings, get_settings
from app.integrations.email import RecordingEmailSender
from app.integrations.midtrans.fake import FakePaymentGateway
from app.models.activity import AdminActivity
from app.models.auth import User
from app.models.base import utcnow
from app.models.orders import Order
from app.models.push import PushBroadcast, PushOutbox, PushSubscription
from app.services import orders as order_service
from app.services import push, stock
from app.services.stock import StockChange
from tests.factories import bearer, customer, place_order, product, staff, superadmin

pytestmark = pytest.mark.db

KEYS = {"p256dh": "B" + "A" * 86, "auth": "a" * 22}
FCM = "https://fcm.googleapis.com/fcm/send/"


def endpoint(name: str) -> str:
    return FCM + name + "-" + uuid.uuid4().hex


@pytest.fixture
async def sender(
    monkeypatch: pytest.MonkeyPatch, session_factory: async_sessionmaker[AsyncSession]
) -> AsyncIterator[push.RecordingPushSender]:
    """Push on (dev keys), delivered by the background task into a recording sender."""
    s = get_settings()
    monkeypatch.setattr(s, "vapid_public_key", "BPub" + "x" * 83)
    monkeypatch.setattr(s, "vapid_private_key", "priv")
    monkeypatch.setattr(s, "vapid_subject", "mailto:toko@example.com")
    monkeypatch.setattr(s, "push_delivery", "background")
    rec = push.RecordingPushSender()
    push.configure(sender=lambda: rec, session_factory=session_factory)
    yield rec
    await push.drain()
    push.configure()


async def subscribe(
    client: httpx.AsyncClient,
    user: User,
    ep: str,
    *,
    audience: str = "customer",
    categories: list[str] | None = None,
) -> httpx.Response:
    body: dict[str, Any] = {"endpoint": ep, "keys": KEYS, "audience": audience}
    if categories is not None:
        body["categories"] = categories
    scope = "admin" if audience == "staff" else "shop"
    return await client.post("/api/v1/push/subscriptions", json=body, headers=bearer(user, scope))


def no_personal_data(payload: dict[str, Any], *words: str) -> None:
    text = json.dumps(payload).lower()
    for w in ("@", "+62", "budi", "jl. mawar", "bekasi", *[w.lower() for w in words]):
        assert w not in text, (w, payload)


# ---------------------------------------------------------------- config + settings


async def test_config_is_off_without_keys(client: httpx.AsyncClient) -> None:
    body = (await client.get("/api/v1/push/config")).json()
    assert body["enabled"] is False and body["public_key"] is None


async def test_config_with_keys(
    client: httpx.AsyncClient, sender: push.RecordingPushSender
) -> None:
    body = (await client.get("/api/v1/push/config")).json()
    assert body["enabled"] and body["public_key"].startswith("BPub")
    assert [(c["key"], c["default"]) for c in body["customer_categories"]] == [
        ("orders", True),
        ("promo", False),
    ]


def test_vapid_values_go_together() -> None:
    with pytest.raises(ValueError, match="go together"):
        Settings(app_env="test", vapid_public_key="x")  # pyright: ignore[reportCallIssue]
    with pytest.raises(ValueError, match="mailto"):
        Settings(  # pyright: ignore[reportCallIssue]
            app_env="test", vapid_public_key="a", vapid_private_key="b", vapid_subject="toko"
        )


def test_only_known_push_services() -> None:
    assert push.is_push_service("https://fcm.googleapis.com/fcm/send/abc")
    assert push.is_push_service("https://updates.push.services.mozilla.com/wpush/v2/x")
    assert push.is_push_service("https://web.push.apple.com/QGx")
    assert push.is_push_service("https://wns2-sg2p.notify.windows.com/w/?token=x")
    for bad in (
        "http://fcm.googleapis.com/x",
        "https://fcm.googleapis.com.evil.example/x",
        "https://169.254.169.254/latest",
        "https://localhost/x",
        "https://user@fcm.googleapis.com/x",
        "https://fcm.googleapis.com:8443/x",
    ):
        assert not push.is_push_service(bad), bad


# ---------------------------------------------------------------- subscriptions


async def test_subscribe_needs_login_origin_and_push_on(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await customer(session)
    ep = endpoint("off")
    assert (await subscribe(client, user, ep)).json()["error"]["code"] == "PUSH_OFF"
    res = await client.post("/api/v1/push/subscriptions", json={"endpoint": ep, "keys": KEYS})
    assert res.status_code == 401
    res = await client.post(
        "/api/v1/push/subscriptions",
        json={"endpoint": ep, "keys": KEYS},
        headers={**bearer(user, "shop"), "Origin": "https://evil.example"},
    )
    assert res.status_code == 403 and res.json()["error"]["code"] == "BAD_ORIGIN"


async def test_customer_subscription_defaults_and_device_list(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    user = await customer(session)
    ep = endpoint("hp")
    res = await subscribe(client, user, ep)
    assert res.status_code == 200, res.text
    assert res.json()["categories"] == ["orders"]  # promo off by default (UU PDP)
    # Promo on for this device.
    res = await subscribe(client, user, ep, categories=["orders", "promo"])
    assert res.json()["categories"] == ["orders", "promo"]
    devices = (await client.get("/api/v1/push/subscriptions", headers=bearer(user, "shop"))).json()
    assert len(devices) == 1 and devices[0]["device_key"] == res.json()["device_key"]
    # Customers can't pick staff events.
    bad = await subscribe(client, user, ep, categories=["new_order"])
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "PUSH_CATEGORY_INVALID"
    # Not a known push service: refused (no requests to internal hosts).
    res = await subscribe(client, user, "https://10.0.0.5/push/abcdefghijklmn")
    assert res.status_code == 422 and res.json()["error"]["code"] == "PUSH_ENDPOINT_INVALID"


async def test_remove_device_by_id_and_by_endpoint(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    user, other = await customer(session), await customer(session, "lain@example.com")
    a, b = endpoint("a"), endpoint("b")
    ida = (await subscribe(client, user, a)).json()["id"]
    await subscribe(client, user, b)
    # Someone else can't remove it.
    res = await client.delete(f"/api/v1/push/subscriptions/{ida}", headers=bearer(other, "shop"))
    assert res.status_code == 404
    res = await client.delete(f"/api/v1/push/subscriptions/{ida}", headers=bearer(user, "shop"))
    assert res.status_code == 204
    res = await client.request(
        "DELETE", "/api/v1/push/subscriptions", json={"endpoint": b}, headers=bearer(user, "shop")
    )
    assert res.status_code == 204
    assert (await session.exec(select(PushSubscription))).all() == []


async def test_logout_removes_this_device(
    client: httpx.AsyncClient,
    session: AsyncSession,
    mailbox: RecordingEmailSender,
    sender: push.RecordingPushSender,
) -> None:
    from tests.test_auth import login

    token = (await login(client, mailbox)).json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    ep, kept = endpoint("logout"), endpoint("kept")
    for e in (ep, kept):
        res = await client.post(
            "/api/v1/push/subscriptions", json={"endpoint": e, "keys": KEYS}, headers=auth
        )
        assert res.status_code == 200, res.text
    res = await client.post("/api/v1/auth/logout", json={"push_endpoint": ep})
    assert res.status_code == 204
    left = (await session.exec(select(PushSubscription.endpoint))).all()
    assert left == [kept]


async def test_a_browser_shared_by_shop_and_admin_keeps_both_sides(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    person = await staff(session, {"orders": ["list"]})
    ep = endpoint("shared")
    await subscribe(client, person, ep)
    res = await subscribe(client, person, ep, audience="staff")
    assert res.status_code == 200, res.text
    assert res.json()["categories"] == ["new_order", "order_unprocessed", "orders"]
    # Staff events need an admin session.
    res = await client.post(
        "/api/v1/push/subscriptions",
        json={"endpoint": ep, "keys": KEYS, "audience": "staff"},
        headers=bearer(person, "shop"),
    )
    assert res.status_code == 403
    # Events outside the person's sections are refused.
    res = await subscribe(client, person, ep, audience="staff", categories=["low_stock"])
    assert res.status_code == 422


async def test_customers_cant_subscribe_as_staff(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    user = await customer(session)
    res = await subscribe(client, user, endpoint("x"), audience="staff")
    assert res.status_code == 404


# ---------------------------------------------------------------- order updates + staff RBAC


async def test_paid_order_reaches_customer_devices_and_only_allowed_staff(
    client: httpx.AsyncClient,
    session: AsyncSession,
    gateway: FakePaymentGateway,
    sender: push.RecordingPushSender,
) -> None:
    buyer = await customer(session, "budi@example.com")
    phone, laptop, removed = endpoint("phone"), endpoint("laptop"), endpoint("removed")
    for ep in (phone, laptop, removed):
        await subscribe(client, buyer, ep)
    rid = (await client.get("/api/v1/push/subscriptions", headers=bearer(buyer, "shop"))).json()
    gone = next(d["id"] for d in rid if d["device_key"] == push_devices_key(removed))
    await client.delete(f"/api/v1/push/subscriptions/{gone}", headers=bearer(buyer, "shop"))

    cs = await staff(session, {"orders": ["list"]}, email="cs@toko.id")
    gudang = await staff(session, {"inventory": ["list"]}, email="gudang@toko.id")
    cs_ep, gudang_ep = endpoint("cs"), endpoint("gudang")
    assert (await subscribe(client, cs, cs_ep, audience="staff")).status_code == 200
    assert (await subscribe(client, gudang, gudang_ep, audience="staff")).status_code == 200
    # A staff member without `orders` can't even pick the event…
    res = await subscribe(client, gudang, gudang_ep, audience="staff", categories=["new_order"])
    assert res.status_code == 422
    # …and a row that has it anyway (granted earlier, revoked since) is filtered at send time.
    row = (
        await session.exec(select(PushSubscription).where(PushSubscription.endpoint == gudang_ep))
    ).one()
    row.categories = [*row.categories, "new_order"]
    await session.commit()

    _, [v] = await product(session, variants=[("PUSH-1", 125_000, 9)])
    order = await place_order(session, buyer, [(v, 1)])
    note = gateway.set(order.number, f"{order.total}.00", "settlement", "qris")
    res = await client.post(
        "/api/v1/payments/midtrans/notification", json=note, headers={"Origin": ""}
    )
    assert res.status_code == 200, res.text
    await push.drain()

    for ep in (phone, laptop):
        [p] = sender.to(ep)
        assert p["title"] == "Pembayaran diterima"
        assert p["url"] == f"/akun/pesanan/{order.id}" and p["tag"] == f"order-{order.number}"
        assert order.number in p["body"] and p["icon"]
        no_personal_data(p, "budi@example.com")
    assert sender.to(removed) == []
    [staff_push] = sender.to(cs_ep)
    assert staff_push["title"] == "Pesanan baru"
    assert staff_push["body"] == f"{order.number} · Rp145.000"
    assert staff_push["url"] == f"/admin/orders/{order.id}"
    no_personal_data(staff_push)
    assert sender.to(gudang_ep) == []
    urgencies = {t.endpoint: u for t, _, _, u in sender.sent}
    assert urgencies[cs_ep] == "high" and urgencies[phone] == "normal"


def push_devices_key(ep: str) -> str:
    from app.services.push_devices import device_key

    return device_key(ep)


async def test_suspended_staff_get_nothing_on_the_next_event(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    cs = await staff(session, {"orders": ["list"]}, email="cs@toko.id")
    ep = endpoint("cs")
    await subscribe(client, cs, ep, audience="staff")
    cs.staff_status = "suspended"
    await session.commit()
    push.order_status_changed(
        session,
        order_id=uuid.uuid4(),
        user_id=cs.id,
        number="PSH-1",
        status="paid",
        total=1,
    )
    await session.commit()
    await push.drain()
    assert sender.to(ep) == []


async def test_shipped_delivered_expired_updates(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    owner = await superadmin(session)
    buyer = await customer(session)
    ep = endpoint("hp")
    await subscribe(client, buyer, ep)
    _, [v] = await product(session, variants=[("SHIP-1", 50_000, 9)])
    order = await place_order(session, buyer, [(v, 1)])
    order = await order_service.get_order(session, order.id, lock=True)
    await order_service.apply_paid(session, order, method="qris")
    await order_service.set_status(session, order, "processing", owner.id, "")
    await order_service.ship(session, order, "jp123", "jne", owner.id, "")
    await order_service.set_status(session, order, "delivered", owner.id, "")
    await session.commit()

    unpaid = await place_order(session, buyer, [(v, 1)])
    unpaid = await order_service.get_order(session, unpaid.id, lock=True)
    await order_service.release_order(
        session, unpaid, "expired", source="system", user_id=None, note="habis"
    )
    await session.commit()
    await push.drain()
    titles = [p["title"] for p in sender.to(ep)]
    assert titles == [
        "Pembayaran diterima",
        "Pesanan dikirim",
        "Pesanan sampai",
        "Pesanan kedaluwarsa",
    ]
    shipped = sender.to(ep)[1]
    assert "JNE" in shipped["body"] and "JP123" in shipped["body"]


async def test_nothing_is_sent_for_a_rolled_back_change(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    buyer = await customer(session)
    ep = endpoint("hp")
    await subscribe(client, buyer, ep)
    _, [v] = await product(session, variants=[("RB-1", 50_000, 9)])
    order = await place_order(session, buyer, [(v, 1)])
    order = await order_service.get_order(session, order.id, lock=True)
    await order_service.apply_paid(session, order, method="qris")
    await session.rollback()
    await push.drain()
    assert sender.sent == []
    assert (await session.exec(select(PushOutbox))).all() == []


async def test_customer_opt_out_of_order_updates(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    buyer = await customer(session)
    ep = endpoint("hp")
    await subscribe(client, buyer, ep, categories=[])
    push.notify_users(session, [buyer.id], "order_paid", push.Payload("t", "b", "/akun", "x"))
    await session.commit()
    await push.drain()
    assert sender.sent == []


# ---------------------------------------------------------------- failures


async def test_gone_deletes_and_three_failures_disable(
    client: httpx.AsyncClient,
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
    sender: push.RecordingPushSender,
) -> None:
    buyer = await customer(session)
    gone, flaky, fine = endpoint("gone"), endpoint("flaky"), endpoint("fine")
    for ep in (gone, flaky, fine):
        await subscribe(client, buyer, ep)
    sender.status = {gone: 410, flaky: 500}
    for _ in range(3):
        push.notify_users(session, [buyer.id], "order_paid", push.Payload("t", "b", "/akun", "x"))
        await session.commit()
        await push.drain()
    buyer_id = buyer.id
    session.expire_all()
    rows = {r.endpoint: r for r in (await session.exec(select(PushSubscription))).all()}
    assert gone not in rows
    assert rows[flaky].failures == 3 and rows[flaky].disabled_at is not None
    assert rows[fine].failures == 0 and rows[fine].last_sent_at is not None
    assert len(sender.to(fine)) == 3
    # A disabled device is skipped until the browser subscribes again.
    push.notify_users(session, [buyer_id], "order_paid", push.Payload("t", "b", "/akun", "x"))
    await session.commit()
    await push.drain()
    last = (
        await session.exec(select(PushOutbox).order_by(col(PushOutbox.created_at).desc()))
    ).first()
    assert last is not None and last.result == {"sent": 1, "delivered": 1, "gone": 0, "failed": 0}
    sender.status = {}
    await session.refresh(buyer)
    res = await subscribe(client, buyer, flaky)
    assert res.json()["disabled"] is False


async def test_old_events_are_dropped_not_sent(
    client: httpx.AsyncClient,
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
    sender: push.RecordingPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buyer = await customer(session)
    ep = endpoint("hp")
    await subscribe(client, buyer, ep)
    monkeypatch.setattr(get_settings(), "push_delivery", "worker")  # nothing sends on commit
    row = push.notify_users(
        session, [buyer.id], "order_expiring", push.Payload("t", "b", "/akun", "x"), ttl=60
    )
    assert row is not None
    row.created_at = utcnow() - timedelta(minutes=5)
    await session.commit()
    await push.drain()
    assert sender.sent == []
    result = await push.deliver_pending(session_factory, sender)
    assert result.events == 1 and sender.sent == []
    await session.refresh(row)
    assert row.result == {"skipped": "expired"} and row.sent_at is not None


async def test_worker_mode_waits_for_the_worker(
    client: httpx.AsyncClient,
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
    sender: push.RecordingPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buyer = await customer(session)
    ep = endpoint("hp")
    await subscribe(client, buyer, ep)
    monkeypatch.setattr(get_settings(), "push_delivery", "worker")
    push.notify_users(session, [buyer.id], "order_paid", push.Payload("t", "b", "/akun", "x"))
    await session.commit()
    await push.drain()
    assert sender.sent == []
    await push.deliver_pending(session_factory, sender)
    assert len(sender.to(ep)) == 1
    # Claimed rows are never sent twice.
    await push.deliver_pending(session_factory, sender)
    assert len(sender.to(ep)) == 1


# ---------------------------------------------------------------- other staff events


async def staff_device(
    client: httpx.AsyncClient, session: AsyncSession, grants: dict[str, list[str]], email: str
) -> str:
    person = await staff(session, grants, email=email)
    ep = endpoint(email.split("@")[0])
    res = await subscribe(client, person, ep, audience="staff")
    assert res.status_code == 200, res.text
    return ep


async def test_low_stock_fires_once_when_crossing(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    ep = await staff_device(client, session, {"inventory": ["list"]}, "gudang@toko.id")
    _, [v] = await product(session, variants=[("LOW-1", 10_000, 7)])  # threshold 5
    await stock.apply(session, [StockChange(v.id, -1)], "adjustment", note="")  # 6
    await stock.apply(session, [StockChange(v.id, -2)], "adjustment", note="")  # 4: crosses
    await stock.apply(session, [StockChange(v.id, -1)], "adjustment", note="")  # 3: already low
    await session.commit()
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Stok menipis" and "LOW-1" in p["body"] and "tinggal 4" in p["body"]


async def test_contact_form_alerts_content_staff_without_the_message(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    from app.services import content as content_service

    ep = await staff_device(client, session, {"content": ["list"]}, "konten@toko.id")
    other = await staff_device(client, session, {"orders": ["list"]}, "cs@toko.id")
    row = await content_service.get_settings_row(session)
    row.data = {**row.data, "contact_email": "toko@example.com"}
    session.add(row)
    await session.commit()
    res = await client.post(
        "/api/v1/content/contact",
        json={
            "name": "Budi Rahasia",
            "email": "budi.rahasia@example.com",
            "phone": "+6281234567890",
            "message": "Alamat saya Jl. Mawar 1",
        },
    )
    assert res.status_code in (200, 202, 204), res.text
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Pesan baru"
    no_personal_data(p, "rahasia", "mawar")
    assert sender.to(other) == []


async def test_bad_signature_alerts_payments_staff_once_an_hour(
    client: httpx.AsyncClient,
    session: AsyncSession,
    gateway: FakePaymentGateway,
    sender: push.RecordingPushSender,
) -> None:
    ep = await staff_device(client, session, {"payments": ["list"]}, "finance@toko.id")
    note = gateway.set("PSH-000000-XXXX", "1000.00", "settlement")
    for _ in range(2):
        res = await client.post(
            "/api/v1/payments/midtrans/notification",
            json={**note, "signature_key": "0" * 128},
            headers={"Origin": ""},
        )
        assert res.status_code == 401
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Notifikasi Midtrans ditolak" and p["url"] == "/admin/payments"


async def test_marketplace_failure_alerts_once_a_day(
    session: AsyncSession,
    client: httpx.AsyncClient,
    sender: push.RecordingPushSender,
) -> None:
    ep = await staff_device(client, session, {"marketplace": ["list"]}, "mp@toko.id")
    for _ in range(2):
        await push.marketplace_failed(session, "shopee", "Token ditolak")
        await session.commit()
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Sinkronisasi marketplace gagal" and "shopee" in p["body"]


# ---------------------------------------------------------------- scheduled alerts


async def test_expiry_reminder_from_the_expire_job_once(
    client: httpx.AsyncClient,
    session: AsyncSession,
    sender: push.RecordingPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buyer = await customer(session)
    ep = endpoint("hp")
    await subscribe(client, buyer, ep)
    _, [v] = await product(session, variants=[("EXP-1", 50_000, 9)])
    soon = await place_order(session, buyer, [(v, 1)], payment_method="bca_va")
    later = await place_order(session, buyer, [(v, 1)], payment_method="bca_va")
    qris = await place_order(session, buyer, [(v, 1)], payment_method="qris")
    soon.expires_at = utcnow() + timedelta(minutes=25)
    qris.expires_at = utcnow() + timedelta(minutes=10)
    later.expires_at = utcnow() + timedelta(hours=5)
    session.add_all([soon, later, qris])
    await session.commit()
    monkeypatch.setattr(get_settings(), "jobs_secret", "rahasia-job")
    for _ in range(2):  # the cron and the lazy sweep both run it: one reminder
        res = await client.post(
            "/api/v1/jobs/expire-orders",
            headers={"Authorization": "Bearer rahasia-job", "Origin": ""},
        )
        assert res.status_code == 200, res.text
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Segera bayar pesananmu" and soon.number in p["body"]
    assert p["url"] == f"/akun/pesanan/{soon.id}"
    [(_, _, ttl, urgency)] = sender.sent
    assert ttl == push.REMINDER_TTL and urgency == "high"


async def test_push_alerts_job_unprocessed_orders(
    client: httpx.AsyncClient,
    session: AsyncSession,
    sender: push.RecordingPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ep = await staff_device(client, session, {"orders": ["list"]}, "cs@toko.id")
    buyer = await customer(session)
    _, [v] = await product(session, variants=[("UNP-1", 50_000, 9)])
    old = await place_order(session, buyer, [(v, 1)])
    fresh = await place_order(session, buyer, [(v, 1)])
    ancient = await place_order(session, buyer, [(v, 1)])  # before push was on: no alert
    for o, hours in ((old, 5), (fresh, 1), (ancient, 24 * 30)):
        row = await session.get(Order, o.id)
        assert row is not None
        row.status, row.paid_at = "paid", utcnow() - timedelta(hours=hours)
    await session.commit()
    monkeypatch.setattr(get_settings(), "jobs_secret", "rahasia-job")
    for _ in range(2):
        res = await client.post(
            "/api/v1/jobs/push-alerts",
            headers={"Authorization": "Bearer rahasia-job", "Origin": ""},
        )
        assert res.status_code == 200, res.text
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Pesanan belum diproses" and old.number in p["body"]
    assert "4 jam" in p["body"]


async def test_push_alerts_job_needs_the_secret(client: httpx.AsyncClient) -> None:
    res = await client.post("/api/v1/jobs/push-alerts", headers={"Origin": ""})
    assert res.status_code in (401, 503)


# ---------------------------------------------------------------- A23


async def test_a23_events_only_for_listable_sections_and_test_push(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    person = await staff(session, {"orders": ["list"], "inventory": ["view"]})
    res = await client.get("/api/v1/admin/notifikasi/events", headers=bearer(person))
    assert res.status_code == 200, res.text
    assert {e["key"] for e in res.json()} == {"new_order", "order_unprocessed", "low_stock"}
    ep = endpoint("laptop")
    await subscribe(client, person, ep, audience="staff")
    res = await client.post(
        "/api/v1/admin/notifikasi/test", json={"endpoint": ep}, headers=bearer(person)
    )
    assert res.json() == {"queued": True, "devices": 1}
    await push.drain()
    [p] = sender.to(ep)
    assert p["title"] == "Tes notifikasi"
    owner = await superadmin(session)
    events = (await client.get("/api/v1/admin/notifikasi/events", headers=bearer(owner))).json()
    assert len(events) == len(push.STAFF_EVENTS)
    buyer = await customer(session, "c@example.com")
    res = await client.get("/api/v1/admin/notifikasi/events", headers=bearer(buyer))
    assert res.status_code == 404


# ---------------------------------------------------------------- A24


async def test_a24_broadcast_reaches_only_promo_devices_once_a_day(
    client: httpx.AsyncClient, session: AsyncSession, sender: push.RecordingPushSender
) -> None:
    editor = await staff(session, {"content": ["list", "create", "update"]}, email="k@toko.id")
    a, b = await customer(session, "a@example.com"), await customer(session, "b@example.com")
    promo, plain = endpoint("promo"), endpoint("plain")
    await subscribe(client, a, promo, categories=["orders", "promo"])
    await subscribe(client, b, plain)
    listing = (await client.get("/api/v1/admin/content/push", headers=bearer(editor))).json()
    assert listing["enabled"] and listing["audience_devices"] == 1

    body = {
        "title": "Promo akhir tahun",
        "body": "Diskon 20% semua makanan kucing.",
        "url": "/shop",
    }
    res = await client.post("/api/v1/admin/content/push", json=body, headers=bearer(editor))
    assert res.status_code == 201, res.text
    await push.drain()
    [p] = sender.to(promo)
    assert p["title"] == "Promo akhir tahun" and p["url"] == "/shop"
    assert sender.to(plain) == []
    again = await client.post("/api/v1/admin/content/push", json=body, headers=bearer(editor))
    assert again.status_code == 409 and again.json()["error"]["code"] == "BROADCAST_DAILY_LIMIT"
    [row] = (await client.get("/api/v1/admin/content/push", headers=bearer(editor))).json()["items"]
    assert row["status"] == "sent" and row["recipients"] == 1 and row["delivered"] == 1
    logged = (
        await session.exec(select(AdminActivity).where(AdminActivity.action == "push_broadcast"))
    ).all()
    assert len(logged) == 1 and logged[0].details == {
        "title": "Promo akhir tahun",
        "recipients": 1,
        "delivered": 1,
        "failed": 0,
    }
    create_logged = (
        await session.exec(
            select(AdminActivity).where(
                AdminActivity.entity == "push_broadcast", AdminActivity.action == "create"
            )
        )
    ).all()
    assert len(create_logged) == 1


async def test_a24_schedule_cancel_and_job(
    client: httpx.AsyncClient,
    session: AsyncSession,
    sender: push.RecordingPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    editor = await staff(session, {"content": ["list", "create", "update"]}, email="k@toko.id")
    a = await customer(session, "a@example.com")
    ep = endpoint("promo")
    await subscribe(client, a, ep, categories=["orders", "promo"])
    at = (utcnow() + timedelta(days=2)).isoformat()
    body = {"title": "Info toko", "body": "Toko tutup tanggal merah.", "url": "/", "send_at": at}
    res = await client.post("/api/v1/admin/content/push", json=body, headers=bearer(editor))
    assert res.status_code == 201 and res.json()["status"] == "scheduled"
    bid = res.json()["id"]
    res = await client.post(f"/api/v1/admin/content/push/{bid}/cancel", headers=bearer(editor))
    assert res.json()["status"] == "cancelled"
    # The day is free again after a cancel.
    res = await client.post("/api/v1/admin/content/push", json=body, headers=bearer(editor))
    assert res.status_code == 201
    row = await session.get(PushBroadcast, uuid.UUID(res.json()["id"]))
    assert row is not None
    row.scheduled_at = utcnow() - timedelta(minutes=1)
    await session.commit()
    monkeypatch.setattr(get_settings(), "jobs_secret", "rahasia-job")
    res = await client.post(
        "/api/v1/jobs/push-alerts", headers={"Authorization": "Bearer rahasia-job", "Origin": ""}
    )
    assert res.json()["broadcasts"] == 1
    await push.drain()
    assert [p["title"] for p in sender.to(ep)] == ["Info toko"]


async def test_a24_rules(
    client: httpx.AsyncClient,
    session: AsyncSession,
    sender: push.RecordingPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader = await staff(session, {"content": ["list"]}, email="r@toko.id")
    body = {"title": "Promo", "body": "Diskon besar", "url": "/shop"}
    res = await client.post("/api/v1/admin/content/push", json=body, headers=bearer(reader))
    assert res.status_code == 403
    editor = await staff(session, {"content": ["create"]}, email="k@toko.id")
    for bad in ({"url": "https://evil.example"}, {"url": "//evil.example"}, {"title": "x"}):
        res = await client.post(
            "/api/v1/admin/content/push", json={**body, **bad}, headers=bearer(editor)
        )
        assert res.status_code == 422, bad
    past = (utcnow() - timedelta(hours=2)).isoformat()
    res = await client.post(
        "/api/v1/admin/content/push", json={**body, "send_at": past}, headers=bearer(editor)
    )
    assert res.json()["error"]["code"] == "BROADCAST_IN_PAST"
    # Open question 17: one switch turns broadcasts off.
    monkeypatch.setattr(get_settings(), "push_broadcasts_enabled", False)
    res = await client.post("/api/v1/admin/content/push", json=body, headers=bearer(editor))
    assert res.status_code == 409 and res.json()["error"]["code"] == "PUSH_BROADCASTS_OFF"
    config = (await client.get("/api/v1/push/config")).json()
    assert config["broadcasts_enabled"] is False
    assert [c["key"] for c in config["customer_categories"]] == ["orders"]
