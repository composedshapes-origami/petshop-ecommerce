"""RBAC end to end (A13-A16, D20, D25-D27)."""

import uuid

import httpx
import pytest
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.integrations.email import RecordingEmailSender
from app.models.activity import AdminActivity
from app.models.auth import Role, User
from app.models.rbac import MenuNode
from tests.factories import admin_node_ids, bearer, customer, seed_rbac, staff, superadmin

pytestmark = pytest.mark.db

BRANDING = "/api/v1/admin/branding"


async def log_rows(session: AsyncSession, **where: object) -> list[AdminActivity]:
    stmt = select(AdminActivity).order_by(col(AdminActivity.created_at))
    for k, v in where.items():
        stmt = stmt.where(getattr(AdminActivity, k) == v)
    return list((await session.exec(stmt)).all())


# ------------------------------------------------------------- access checks


async def test_customer_gets_404_and_is_logged(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await seed_rbac(session)
    user = await customer(session)
    r = await client.get(BRANDING, headers=bearer(user))
    assert r.status_code == 404
    [row] = await log_rows(session, user_id=user.id)
    assert (row.status_code, row.path) == (404, BRANDING)


async def test_staff_needs_the_exact_permission(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    viewer = await staff(session, {"branding": ["view"]})
    h = bearer(viewer)
    assert (await client.get(BRANDING, headers=h)).status_code == 200
    r = await client.put(f"{BRANDING}/draft", json={"store_name": "X Y"}, headers=h)
    assert r.status_code == 403
    assert r.json()["error"]["details"] == {"menu": "branding", "action": "update"}

    denied = await log_rows(session, granted=False)
    assert [(d.menu_key, d.action, d.status_code) for d in denied] == [("branding", "update", 403)]


async def test_suspended_staff_is_refused(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await staff(session, {"branding": ["view"]}, status="suspended")
    r = await client.get(BRANDING, headers=bearer(user))
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "STAFF_SUSPENDED"


async def test_superadmin_sections_ignore_rbac_grants(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    everything = {
        k: ["list", "view", "create", "update", "delete", "export"] for k in ("branding",)
    }
    user = await staff(session, everything)
    for path in ("/api/v1/admin/roles", "/api/v1/admin/users", "/api/v1/admin/activity"):
        r = await client.get(path, headers=bearer(user))
        assert r.status_code == 403, path
        assert r.json()["error"]["code"] == "SUPERADMIN_ONLY"


async def test_me_lists_permissions_and_sidebar_nodes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await staff(session, {"branding": ["update"], "orders": ["view", "export"]})
    me = (await client.get("/api/v1/auth/me", headers=bearer(user))).json()
    assert me["staff_status"] == "active"
    assert me["permissions"] == {
        "branding": ["list", "update"],
        "orders": ["list", "view", "export"],
    }
    assert len(me["admin_node_ids"]) == 2

    side = (await client.get("/api/v1/admin/menus/sidebar", headers=bearer(user))).json()
    texts = [n["text"] for n in side["nodes"]]
    # Parents without allowed children are dropped; Notifikasi (A23) is every staff member's.
    assert texts == ["Pesanan", "Tampilan", "Notifikasi"]
    assert [c["text"] for c in side["nodes"][1]["children"]] == ["Tampilan Toko"]


async def test_superadmin_me_has_everything(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    me = (await client.get("/api/v1/auth/me", headers=bearer(owner))).json()
    assert me["is_superadmin"] and me["staff_status"] == "active"
    assert me["permissions"]["orders"] == ["list", "view", "create", "update", "delete", "export"]
    side = (await client.get("/api/v1/admin/menus/sidebar", headers=bearer(owner))).json()
    assert [n["text"] for n in side["nodes"]][-2:] == ["Pengaturan Admin", "Notifikasi"]


# ------------------------------------------------------------- roles + grants


async def test_role_crud_and_guards(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    r = await client.post("/api/v1/admin/roles", json={"name": "Gudang"}, headers=h)
    assert r.status_code == 201
    role_id = r.json()["id"]
    dup = await client.post("/api/v1/admin/roles", json={"name": "gudang"}, headers=h)
    assert dup.json()["error"]["code"] == "ROLE_EXISTS"
    # The failed create was rolled back but still logged (D27).
    assert len((await session.exec(select(Role).where(col(Role.name).ilike("gudang")))).all()) == 1
    failed = await log_rows(session, status_code=409)
    assert failed and failed[0].action == "create"

    r = await client.patch(
        f"/api/v1/admin/roles/{role_id}", json={"name": "Gudang Bekasi"}, headers=h
    )
    assert r.json()["name"] == "Gudang Bekasi"
    [upd] = await log_rows(session, action="update", entity="role")
    assert upd.before == {"name": "Gudang"} and upd.after == {"name": "Gudang Bekasi"}

    roles = (await client.get("/api/v1/admin/roles", headers=h)).json()
    system = next(x for x in roles if x["is_system"])
    locked = await client.patch(
        f"/api/v1/admin/roles/{system['id']}", json={"name": "Boss"}, headers=h
    )
    assert locked.json()["error"]["code"] == "ROLE_LOCKED"
    in_use = await client.delete(f"/api/v1/admin/roles/{system['id']}", headers=h)
    assert in_use.json()["error"]["code"] == "ROLE_LOCKED"
    assert (await client.delete(f"/api/v1/admin/roles/{role_id}", headers=h)).status_code == 204


async def test_role_in_use_cannot_be_deleted(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    worker = await staff(session)
    role = (await session.exec(select(Role).where(col(Role.name).like("role-%")))).one()
    r = await client.delete(f"/api/v1/admin/roles/{role.id}", headers=h)
    assert r.json()["error"]["code"] == "ROLE_IN_USE"
    assert worker.id


async def test_grants_imply_list_and_refuse_superadmin_sections(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    role_id = (await client.post("/api/v1/admin/roles", json={"name": "CS"}, headers=h)).json()[
        "id"
    ]
    orders = [str(i) for i in await admin_node_ids(session, "orders")]
    r = await client.put(
        f"/api/v1/admin/roles/{role_id}/permissions",
        json={"update": orders, "export": orders},
        headers=h,
    )
    assert r.status_code == 200, r.text
    assert r.json()["list"] == orders and r.json()["update"] == orders

    users_node = [str(i) for i in await admin_node_ids(session, "users")]
    bad = await client.put(
        f"/api/v1/admin/roles/{role_id}/permissions", json={"list": users_node}, headers=h
    )
    assert bad.json()["error"]["code"] == "INVALID_NODES"
    parent = (await session.exec(select(MenuNode.id).where(MenuNode.text == "Katalog"))).one()
    bad = await client.put(
        f"/api/v1/admin/roles/{role_id}/permissions", json={"list": [str(parent)]}, headers=h
    )
    assert bad.json()["error"]["code"] == "INVALID_NODES"  # parents are derived, never stored

    perms = (await client.get("/api/v1/admin/permissions", headers=h)).json()
    assert [p["label"] for p in perms] == [
        "List",
        "View Details",
        "Create New",
        "Update",
        "Delete",
        "Export",
    ]


# ------------------------------------------------------------- staff


async def test_add_staff_by_email(
    client: httpx.AsyncClient, session: AsyncSession, mailbox: RecordingEmailSender
) -> None:
    h = bearer(await superadmin(session))
    role_id = (await client.post("/api/v1/admin/roles", json={"name": "CS"}, headers=h)).json()[
        "id"
    ]
    shopper = await customer(session, "budi@example.com")
    r = await client.post(
        "/api/v1/admin/users",
        json={"email": " Budi@Example.com ", "name": "Budi", "role_ids": [role_id]},
        headers=h,
    )
    assert r.status_code == 201, r.text
    assert r.json()["id"] == str(shopper.id)  # the customer account is reused
    assert r.json()["staff_status"] == "active"
    assert mailbox.sent[-1].to == "budi@example.com"
    assert "/admin/masuk" in mailbox.sent[-1].text

    again = await client.post(
        "/api/v1/admin/users",
        json={"email": "budi@example.com", "name": "Budi", "role_ids": [role_id]},
        headers=h,
    )
    assert again.json()["error"]["code"] == "STAFF_EXISTS"


async def test_staff_guards(client: httpx.AsyncClient, session: AsyncSession) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    self_suspend = await client.patch(
        f"/api/v1/admin/users/{owner.id}", json={"staff_status": "suspended"}, headers=h
    )
    assert self_suspend.json()["error"]["code"] == "CANNOT_CHANGE_SELF"
    assert (await client.delete(f"/api/v1/admin/users/{owner.id}", headers=h)).json()["error"][
        "code"
    ] == "CANNOT_CHANGE_SELF"

    worker = await staff(session, {"orders": ["view"]})
    s = await client.patch(
        f"/api/v1/admin/users/{worker.id}", json={"staff_status": "suspended"}, headers=h
    )
    assert s.json()["staff_status"] == "suspended"
    assert (
        await client.get("/api/v1/admin/menus/sidebar", headers=bearer(worker))
    ).status_code == 403

    assert (await client.delete(f"/api/v1/admin/users/{worker.id}", headers=h)).status_code == 204
    gone = await session.get(User, worker.id)
    await session.refresh(gone)
    assert gone is not None and gone.staff_status == "none"


async def test_last_superadmin_cannot_be_demoted(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    second = await staff(session, email="partner@toko.id")
    sa_role = (await session.exec(select(Role).where(Role.name == "superadmin"))).one()
    h = bearer(owner)
    # Make `second` a superadmin, then demote: allowed while `owner` remains.
    r = await client.patch(
        f"/api/v1/admin/users/{second.id}", json={"role_ids": [str(sa_role.id)]}, headers=h
    )
    assert r.status_code == 200
    other = await client.post("/api/v1/admin/roles", json={"name": "Lain"}, headers=h)
    r = await client.patch(
        f"/api/v1/admin/users/{second.id}",
        json={"role_ids": [other.json()["id"]]},
        headers=h,
    )
    assert r.status_code == 200
    # Now `second` (a superadmin again) tries to demote the owner, the last other one.
    await client.patch(
        f"/api/v1/admin/users/{second.id}", json={"role_ids": [str(sa_role.id)]}, headers=h
    )
    r = await client.patch(
        f"/api/v1/admin/users/{owner.id}",
        json={"role_ids": [other.json()["id"]]},
        headers=bearer(second),
    )
    assert r.status_code == 200  # owner demoted; `second` is still an active superadmin
    r = await client.patch(
        f"/api/v1/admin/users/{second.id}",
        json={"role_ids": [other.json()["id"]]},
        headers=bearer(second),
    )
    assert r.json()["error"]["code"] == "CANNOT_CHANGE_SELF"


# ------------------------------------------------------------- menus


def tree(*items: dict[str, object]) -> dict[str, object]:
    return {"nodes": list(items)}


def node(text: str, url: str | None = None, children: list[dict[str, object]] | None = None):
    n: dict[str, object] = {"id": str(uuid.uuid7()), "text": text}
    if url:
        n["url"] = url
    if children is not None:
        n["children"] = children
    return n


async def test_menu_builder_round_trip(client: httpx.AsyncClient, session: AsyncSession) -> None:
    editor = await staff(session, {"menus": ["view", "update"]})
    h = bearer(editor)
    body = tree(
        node("Beranda", "/"),
        node("Belanja", None, [node("Anjing", "/anjing"), node("Kucing", "/kucing")]),
        node("Promo", "https://toko.id/promo"),
    )
    r = await client.put("/api/v1/admin/menus/header", json=body, headers=h)
    assert r.status_code == 200, r.text
    public = (await client.get("/api/v1/menus/header")).json()
    assert [n["text"] for n in public["nodes"]] == ["Beranda", "Belanja", "Promo"]
    assert [c["text"] for c in public["nodes"][1]["children"]] == ["Anjing", "Kucing"]
    [row] = await log_rows(session, entity="menu", action="update")
    assert row.details == {"added": 5, "updated": 0, "removed": 5}  # seeded header (0028)


async def test_menu_rules(client: httpx.AsyncClient, session: AsyncSession) -> None:
    editor = await staff(session, {"menus": ["view", "update"]})
    h = bearer(editor)
    deep = tree(node("A", None, [node("B", None, [node("C", "/c")])]))
    assert (await client.put("/api/v1/admin/menus/header", json=deep, headers=h)).json()["error"][
        "code"
    ] == "MENU_TOO_DEEP"
    js = tree(node("X", "javascript:alert(1)"))
    assert (await client.put("/api/v1/admin/menus/footer", json=js, headers=h)).status_code == 422
    # The admin menu decides RBAC sections, so only a SUPERADMIN edits it.
    r = await client.put(
        "/api/v1/admin/menus/admin", json=tree(node("Dasbor", "/admin")), headers=h
    )
    assert r.json()["error"]["code"] == "SUPERADMIN_ONLY"
    assert (await client.get("/api/v1/menus/admin")).status_code == 422  # never public


async def test_repointing_an_admin_node_drops_its_grants(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    worker = await staff(session, {"branding": ["update"]})
    assert (await client.get(BRANDING, headers=bearer(worker))).status_code == 403  # list only

    current = (await client.get("/api/v1/admin/menus/admin", headers=bearer(owner))).json()

    def strip(nodes: list[dict[str, object]]) -> list[dict[str, object]]:
        out: list[dict[str, object]] = []
        for n in nodes:
            m = {k: n[k] for k in ("id", "text") if n.get(k)}
            if n.get("url"):
                m["url"] = n["url"]
                if n["url"] == "/admin/branding":
                    m["url"] = "/admin/orders"  # try to carry branding grants to orders
            if n.get("children") is not None:
                m["children"] = strip(n["children"])  # type: ignore[arg-type]
            out.append(m)
        return out

    r = await client.put(
        "/api/v1/admin/menus/admin", json={"nodes": strip(current["nodes"])}, headers=bearer(owner)
    )
    assert r.status_code == 200, r.text
    me = (await client.get("/api/v1/auth/me", headers=bearer(worker))).json()
    assert "orders" not in me["permissions"]


# ------------------------------------------------------------- activity log


async def test_activity_log_is_superadmin_only_and_filterable(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await superadmin(session)
    h = bearer(owner)
    await client.post("/api/v1/admin/roles", json={"name": "Finance"}, headers=h)
    worker = await staff(session, {"branding": ["view"]})
    await client.put(f"{BRANDING}/draft", json={"store_name": "Nope"}, headers=bearer(worker))

    page = (await client.get("/api/v1/admin/activity?granted=false", headers=h)).json()
    assert page["total"] == 1
    assert page["items"][0]["user_email"] == worker.email
    own = (
        await client.get(f"/api/v1/admin/activity?user_id={owner.id}&action=create", headers=h)
    ).json()
    assert own["items"][0]["entity"] == "role"
    assert own["items"][0]["after"]["name"] == "Finance"
    one = await client.get(f"/api/v1/admin/activity/{own['items'][0]['id']}", headers=h)
    assert one.status_code == 200
    # No way to change it.
    assert (
        await client.delete(f"/api/v1/admin/activity/{own['items'][0]['id']}", headers=h)
    ).status_code == 405
