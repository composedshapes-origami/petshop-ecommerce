"""Store branding (A17, D31): public read, draft → publish, history, guards."""

import io

import httpx
import pytest
from PIL import Image
from pydantic import ValidationError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.bootstrap import ensure_superadmin
from app.core.config import Settings
from app.core.security import create_access_token
from app.integrations.storage import MemoryStorage
from app.models.auth import User
from app.models.brand import BrandVersion
from app.schemas.brand import BrandColors, BrandData
from app.services.contrast import check_contrast, contrast_ratio
from tests.factories import seed_rbac

OWNER = "owner@toko.id"


# --- pure: validation + contrast ---------------------------------------------


def test_defaults_pass_contrast() -> None:
    assert all(c.passes for c in check_contrast(BrandColors()))


def test_contrast_ratio_matches_wcag() -> None:
    assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast_ratio("#ffffff", "#ffffff") == pytest.approx(1.0)
    assert contrast_ratio("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)


@pytest.mark.parametrize(
    "value",
    ["red", "#fff", "#12345g", "#0a2e4a; } body { display:none", "url(x)", "#0a2e4a0"],
)
def test_only_hex_colours_are_accepted(value: str) -> None:
    with pytest.raises(ValidationError):
        BrandColors(ink=value)


def test_hex_is_lowercased() -> None:
    assert BrandColors(ink="#0A2E4A").ink == "#0a2e4a"


def test_unknown_fonts_and_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        BrandData.model_validate({"font_body": "Comic Sans"})
    with pytest.raises(ValidationError):
        BrandData.model_validate({"css": "body{}"})


# --- API ---------------------------------------------------------------------


async def superadmin_headers(session: AsyncSession) -> dict[str, str]:
    await seed_rbac(session)
    owner = await ensure_superadmin(session, Settings(app_env="test", superadmin_email=OWNER))  # pyright: ignore[reportCallIssue]
    assert owner is not None
    return {"Authorization": f"Bearer {create_access_token(owner.id, scope='admin')}"}


async def customer_headers(session: AsyncSession) -> dict[str, str]:
    user = User(email="pelanggan@example.com")
    session.add(user)
    await session.commit()
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def colours(**overrides: str) -> dict[str, str]:
    return {**BrandColors().model_dump(), **overrides}


@pytest.mark.db
async def test_public_brand_starts_with_defaults(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/v1/brand")
    assert r.status_code == 200
    assert r.json()["data"] == BrandData().model_dump()
    assert r.headers["etag"] == f'"{r.json()["version"]}"'
    assert "s-maxage=60" in r.headers["cache-control"]


@pytest.mark.db
async def test_public_brand_honours_etag(client: httpx.AsyncClient) -> None:
    first = await client.get("/api/v1/brand")
    again = await client.get("/api/v1/brand", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304
    assert again.content == b""


@pytest.mark.db
async def test_admin_needs_login_and_permission(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    assert (await client.get("/api/v1/admin/branding")).status_code == 401
    # Customers get a 404: /admin doesn't advertise itself (D25).
    r = await client.get("/api/v1/admin/branding", headers=await customer_headers(session))
    assert r.status_code == 404
    r = await client.put(
        "/api/v1/admin/branding/draft",
        json={"store_name": "Hack"},
        headers=await customer_headers_again(session),
    )
    assert r.status_code == 404


async def customer_headers_again(session: AsyncSession) -> dict[str, str]:
    user = (await session.exec(select(User).where(User.email == "pelanggan@example.com"))).one()
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.mark.db
async def test_draft_publish_changes_the_shop(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await superadmin_headers(session)
    before = (await client.get("/api/v1/brand")).json()

    body = BrandData(store_name="Toko Guk Meong", font_body="nunito").model_dump()
    body["colors"] = colours(navy_900="#123456")
    saved = await client.put("/api/v1/admin/branding/draft", json=body, headers=h)
    assert saved.status_code == 200, saved.text
    assert saved.json()["status"] == "draft"
    assert saved.json()["created_by_email"] == OWNER

    # The draft isn't public yet.
    assert (await client.get("/api/v1/brand")).json()["data"]["store_name"] == "Petshop"

    admin = (await client.get("/api/v1/admin/branding", headers=h)).json()
    assert admin["draft"]["data"]["store_name"] == "Toko Guk Meong"
    assert admin["defaults"] == BrandData().model_dump()

    pub = await client.post("/api/v1/admin/branding/publish", headers=h)
    assert pub.status_code == 200, pub.text
    assert pub.json()["published_by_email"] == OWNER

    after = (await client.get("/api/v1/brand")).json()
    assert after["data"]["store_name"] == "Toko Guk Meong"
    assert after["data"]["colors"]["navy_900"] == "#123456"
    assert after["version"] != before["version"]

    statuses = (await session.exec(select(BrandVersion.status))).all()
    assert sorted(statuses) == ["archived", "published"]
    assert (await client.get("/api/v1/admin/branding", headers=h)).json()["draft"] is None


@pytest.mark.db
async def test_draft_saves_with_bad_contrast_but_publish_refuses(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await superadmin_headers(session)
    body = BrandData().model_dump()
    body["colors"] = colours(muted="#cccccc", navy_900="#eeeeee")
    saved = await client.put("/api/v1/admin/branding/draft", json=body, headers=h)
    assert saved.status_code == 200
    failing = {c["key"] for c in saved.json()["contrast"] if not c["passes"]}
    assert failing == {"muted_on_white", "white_on_navy_900"}

    pub = await client.post("/api/v1/admin/branding/publish", headers=h)
    assert pub.status_code == 422
    assert pub.json()["error"]["code"] == "BRAND_CONTRAST"
    keys = {c["key"] for c in pub.json()["error"]["details"]["failing"]}
    assert keys == {"muted_on_white", "white_on_navy_900"}
    assert (await client.get("/api/v1/brand")).json()["data"]["colors"]["muted"] == "#4b6378"


@pytest.mark.db
async def test_css_injection_is_refused(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = await superadmin_headers(session)
    body = BrandData().model_dump()
    body["colors"]["ink"] = "#000000;}body{background:url(https://evil.example)}"
    r = await client.put("/api/v1/admin/branding/draft", json=body, headers=h)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.db
async def test_publish_without_draft_is_409(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await superadmin_headers(session)
    r = await client.post("/api/v1/admin/branding/publish", headers=h)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "NO_DRAFT"


@pytest.mark.db
async def test_history_restore_and_reset(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = await superadmin_headers(session)
    original = (await client.get("/api/v1/brand")).json()["version"]
    for name in ("Satu", "Dua"):
        await client.put("/api/v1/admin/branding/draft", json={"store_name": name}, headers=h)
        assert (await client.post("/api/v1/admin/branding/publish", headers=h)).status_code == 200

    versions = (await client.get("/api/v1/admin/branding/versions", headers=h)).json()
    assert [v["data"]["store_name"] for v in versions] == ["Dua", "Satu", "Petshop"]
    assert [v["status"] for v in versions] == ["published", "archived", "archived"]

    restored = await client.post(f"/api/v1/admin/branding/versions/{original}/restore", headers=h)
    assert restored.status_code == 200
    assert restored.json()["status"] == "draft"
    assert restored.json()["data"]["store_name"] == "Petshop"
    # Restoring only makes a draft; the shop still shows "Dua".
    assert (await client.get("/api/v1/brand")).json()["data"]["store_name"] == "Dua"

    await client.put("/api/v1/admin/branding/draft", json={"store_name": "Coba"}, headers=h)
    reset = await client.post("/api/v1/admin/branding/reset", headers=h)
    assert reset.json()["data"] == BrandData().model_dump()

    assert (await client.delete("/api/v1/admin/branding/draft", headers=h)).status_code == 204
    drafts = (
        await session.exec(select(BrandVersion).where(col(BrandVersion.status) == "draft"))
    ).all()
    assert drafts == []


@pytest.mark.db
async def test_restore_unknown_version_is_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await superadmin_headers(session)
    r = await client.post(
        "/api/v1/admin/branding/versions/0190a0b0-0000-7000-8000-000000000000/restore", headers=h
    )
    assert r.status_code == 404


@pytest.mark.db
async def test_only_one_draft_ever(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = await superadmin_headers(session)
    for name in ("A1", "B2", "C3"):
        assert (
            await client.put("/api/v1/admin/branding/draft", json={"store_name": name}, headers=h)
        ).status_code == 200
    drafts = (
        await session.exec(select(BrandVersion).where(col(BrandVersion.status) == "draft"))
    ).all()
    assert len(drafts) == 1
    assert drafts[0].data["store_name"] == "C3"


# --- logos -------------------------------------------------------------------


def png(size: tuple[int, int] = (1000, 300), mode: str = "RGBA") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size).save(buf, "PNG")
    return buf.getvalue()


async def upload(
    client: httpx.AsyncClient,
    h: dict[str, str],
    data: bytes | None = None,
    purpose: str = "brand",
) -> httpx.Response:
    return await client.post(
        "/api/v1/admin/media",
        headers=h,
        files={"file": ("logo.png", data or png(), "image/png")},
        data={"purpose": purpose},
    )


@pytest.mark.db
async def test_logo_reaches_the_shop_only_after_publish(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await superadmin_headers(session)
    logo = (await upload(client, h)).json()["id"]
    inverse = (await upload(client, h)).json()["id"]

    saved = await client.put(
        "/api/v1/admin/branding/draft", json={"logo": logo, "logo_inverse": inverse}, headers=h
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["logo"]["id"] == logo
    assert saved.json()["logo_inverse"]["id"] == inverse

    public = (await client.get("/api/v1/brand")).json()
    assert public["data"]["logo"] is None and public["logo"] is None

    assert (await client.post("/api/v1/admin/branding/publish", headers=h)).status_code == 200
    public = (await client.get("/api/v1/brand")).json()
    assert public["data"]["logo"] == logo
    assert public["logo"]["urls"]["400"].startswith("https://img.test/media/")
    assert public["logo"]["width"] == 1000
    assert public["logo_inverse"]["id"] == inverse


@pytest.mark.db
async def test_logo_must_be_a_brand_image(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = await superadmin_headers(session)
    product = (await upload(client, h, purpose="product")).json()["id"]
    wrong = await client.put("/api/v1/admin/branding/draft", json={"logo": product}, headers=h)
    assert wrong.status_code == 422
    assert wrong.json()["error"]["code"] == "WRONG_MEDIA_PURPOSE"
    missing = await client.put(
        "/api/v1/admin/branding/draft",
        json={"logo": "0190a0b0-0000-7000-8000-000000000000"},
        headers=h,
    )
    assert missing.status_code == 404


@pytest.mark.db
async def test_logo_in_any_version_cant_be_deleted(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = await superadmin_headers(session)
    old = (await upload(client, h)).json()["id"]
    new = (await upload(client, h)).json()["id"]
    await client.put("/api/v1/admin/branding/draft", json={"logo": old}, headers=h)
    # In use by a draft.
    r = await client.delete(f"/api/v1/admin/media/{old}", headers=h)
    assert r.json()["error"]["code"] == "MEDIA_IN_USE"

    await client.post("/api/v1/admin/branding/publish", headers=h)
    await client.put("/api/v1/admin/branding/draft", json={"logo_inverse": new}, headers=h)
    await client.post("/api/v1/admin/branding/publish", headers=h)
    # `old` is only in an archived version now, which "Pulihkan" can bring back.
    r = await client.delete(f"/api/v1/admin/media/{old}", headers=h)
    assert r.json()["error"]["code"] == "MEDIA_IN_USE"
    # The footer logo is guarded as well.
    r = await client.delete(f"/api/v1/admin/media/{new}", headers=h)
    assert r.json()["error"]["code"] == "MEDIA_IN_USE"

    loose = (await upload(client, h)).json()["id"]
    assert (await client.delete(f"/api/v1/admin/media/{loose}", headers=h)).status_code == 204


@pytest.mark.db
async def test_restore_brings_the_logo_back_and_reset_clears_it(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = await superadmin_headers(session)
    logo = (await upload(client, h)).json()["id"]
    await client.put("/api/v1/admin/branding/draft", json={"logo": logo}, headers=h)
    version = (await client.post("/api/v1/admin/branding/publish", headers=h)).json()["id"]
    await client.put("/api/v1/admin/branding/draft", json={"store_name": "Tanpa"}, headers=h)
    await client.post("/api/v1/admin/branding/publish", headers=h)
    assert (await client.get("/api/v1/brand")).json()["logo"] is None

    restored = await client.post(f"/api/v1/admin/branding/versions/{version}/restore", headers=h)
    assert restored.json()["logo"]["id"] == logo
    reset = await client.post("/api/v1/admin/branding/reset", headers=h)
    assert reset.json()["logo"] is None and reset.json()["data"]["logo"] is None


@pytest.mark.db
async def test_uploading_a_logo_needs_branding_update(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await superadmin_headers(session)
    r = await upload(client, await customer_headers(session))
    assert r.status_code == 404  # customers don't learn /admin exists (D25)


@pytest.mark.db
async def test_wide_short_logo_is_fine_only_for_the_brand(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = await superadmin_headers(session)
    wide = png((1000, 80))
    assert (await upload(client, h, wide)).status_code == 201
    too_small = await upload(client, h, wide, purpose="product")
    assert too_small.json()["error"]["code"] == "IMAGE_TOO_SMALL"
    narrow = await upload(client, h, png((80, 300)))
    assert narrow.json()["error"]["code"] == "IMAGE_TOO_SMALL"


@pytest.mark.db
async def test_logo_keeps_its_transparency(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = await superadmin_headers(session)
    assert (await upload(client, h, png((600, 200)))).status_code == 201
    for data, _ in storage.objects.values():
        assert Image.open(io.BytesIO(data)).mode == "RGBA"
