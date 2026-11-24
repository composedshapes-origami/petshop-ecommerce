"""Media uploads (D18, D30), product images (R1) and content (A11)."""

import io
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from PIL import Image
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations.storage import MemoryStorage, S3Storage
from tests.factories import bearer, product, staff, superadmin

pytestmark = pytest.mark.db
API = "/api/v1/admin"


def image_bytes(fmt: str = "PNG", size: tuple[int, int] = (2000, 1000), **save: object) -> bytes:
    buf = io.BytesIO()
    mode = "RGBA" if fmt == "PNG" else "RGB"
    Image.new(mode, size, (200, 120, 40, 255) if mode == "RGBA" else (200, 120, 40)).save(
        buf, fmt, **save
    )
    return buf.getvalue()


async def upload(
    client: httpx.AsyncClient,
    h: dict[str, str],
    data: bytes,
    purpose: str = "product",
    name: str = "a.png",
    alt: str = "Biskuit",
) -> httpx.Response:
    return await client.post(
        f"{API}/media",
        headers=h,
        files={"file": (name, data, "image/png")},
        data={"purpose": purpose, "alt": alt},
    )


async def test_upload_makes_webp_sizes_and_drops_the_original(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = bearer(await superadmin(session))
    r = await upload(client, h, image_bytes())
    assert r.status_code == 201, r.text
    m = r.json()
    assert (m["width"], m["height"], m["alt"]) == (2000, 1000, "Biskuit")
    assert sorted(m["urls"], key=int) == ["400", "800", "1600"]
    assert m["src"].endswith("/1600.webp")
    assert len(storage.objects) == 3
    for data, ctype in storage.objects.values():
        assert ctype == "image/webp" and Image.open(io.BytesIO(data)).format == "WEBP"
    small = await upload(client, h, image_bytes("JPEG", (600, 300)), name="s.jpg")
    assert sorted(small.json()["urls"], key=int) == ["400", "600"]  # never upscaled


async def test_exif_rotation_is_applied_and_metadata_dropped(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = bearer(await superadmin(session))
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90° when shown
    r = await upload(client, h, image_bytes("JPEG", (1200, 600), exif=exif.tobytes()), name="p.jpg")
    assert (r.json()["width"], r.json()["height"]) == (600, 1200)
    for data, _ in storage.objects.values():
        assert not Image.open(io.BytesIO(data)).getexif()


async def test_unreachable_bucket_gives_a_clear_error() -> None:
    storage = S3Storage(Settings(s3_endpoint="http://127.0.0.1:9"))
    with pytest.raises(AppError) as caught:
        await storage.put("media/x/400.webp", b"data", "image/webp")
    assert caught.value.code == "STORAGE_UNAVAILABLE"
    assert caught.value.status_code == 503


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            "UNSUPPORTED_IMAGE",
        ),
        (b"\xff\xd8\xff\xe0 not really a jpeg", "UNSUPPORTED_IMAGE"),
        (None, "UNSUPPORTED_IMAGE"),  # GIF
        (b"tiny", "IMAGE_TOO_SMALL"),
    ],
)
async def test_refuses_non_images(
    client: httpx.AsyncClient, session: AsyncSession, data: bytes | None, code: str
) -> None:
    h = bearer(await superadmin(session))
    if data is None:
        data = image_bytes("GIF", (300, 300))
    if data == b"tiny":
        data = image_bytes("PNG", (50, 50))
    r = await upload(client, h, data)
    assert r.status_code == 422 and r.json()["error"]["code"] == code


async def test_size_limit(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "upload_max_bytes", 1000)
    r = await upload(client, bearer(await superadmin(session)), image_bytes())
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


async def test_upload_permission_follows_purpose(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    writer = await staff(session, {"content": ["create"]})
    h = bearer(writer)
    assert (await upload(client, h, image_bytes(), purpose="banner")).status_code == 201
    r = await upload(client, h, image_bytes(), purpose="product")
    assert r.status_code == 403 and r.json()["error"]["details"] == {
        "menu": "products",
        "action": "update",
    }


async def test_product_images_order_cover_and_guards(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = bearer(await superadmin(session))
    p, [v] = await product(session)
    a, b = [(await upload(client, h, image_bytes())).json()["id"] for _ in range(2)]
    banner_img = (await upload(client, h, image_bytes(), purpose="banner")).json()["id"]
    r = await client.put(
        f"{API}/products/{p.id}/images",
        json={"images": [{"media_id": b}, {"media_id": a, "alt": "Samping"}]},
        headers=h,
    )
    assert r.status_code == 200, r.text
    imgs = r.json()["images"]
    assert [i["media_id"] for i in imgs] == [b, a] and imgs[1]["alt"] == "Samping"
    assert imgs[0]["urls"]["400"].startswith("https://img.test/media/")
    wrong = await client.put(
        f"{API}/products/{p.id}/images", json={"images": [{"media_id": banner_img}]}, headers=h
    )
    assert wrong.json()["error"]["code"] == "WRONG_MEDIA_PURPOSE"
    nine = [{"media_id": a}] * 9
    assert (
        await client.put(f"{API}/products/{p.id}/images", json={"images": nine}, headers=h)
    ).status_code == 422
    r = await client.patch(f"{API}/products/variants/{v.id}", json={"image_id": a}, headers=h)
    assert r.json()["image_id"] == a
    in_use = await client.delete(f"{API}/media/{a}", headers=h)
    assert in_use.json()["error"]["code"] == "MEDIA_IN_USE"
    loose = (await upload(client, h, image_bytes())).json()["id"]
    before = len(storage.objects)
    assert (await client.delete(f"{API}/media/{loose}", headers=h)).status_code == 204
    assert len(storage.objects) == before - 3  # every size removed from the bucket


async def test_banners_schedule_and_public_view(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    img = (await upload(client, h, image_bytes(), purpose="banner")).json()["id"]
    now = datetime.now(UTC)
    live = {"title": "Diskon 30%", "image_id": img, "link_url": "/belanja", "cta_label": "Belanja"}
    later = {**live, "title": "Natal", "starts_at": (now + timedelta(days=5)).isoformat()}
    off = {**live, "title": "Lama", "is_active": False}
    for body in (live, later, off):
        assert (
            await client.post(f"{API}/content/banners", json=body, headers=h)
        ).status_code == 201
    assert (
        await client.post(
            f"{API}/content/banners", json={**live, "link_url": "javascript:x"}, headers=h
        )
    ).status_code == 422
    admin = (await client.get(f"{API}/content/banners", headers=h)).json()
    assert {b["title"]: b["is_live"] for b in admin} == {
        "Diskon 30%": True,
        "Natal": False,
        "Lama": False,
    }
    public = (await client.get("/api/v1/content/banners")).json()
    assert [b["title"] for b in public] == ["Diskon 30%"]


async def test_blog_sanitised_scheduled_and_public(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    body = {
        "title": "Cara Memilih Camilan Anjing",
        "body": "<p>Halo<script>x()</script></p>",
        "tags": ["Anjing"],
        "status": "published",
    }
    post = (await client.post(f"{API}/content/blog", json=body, headers=h)).json()
    assert (
        post["slug"] == "cara-memilih-camilan-anjing"
        and post["body"] == "<p>Halo</p>"
        and post["is_live"]
    )
    future = {
        **body,
        "title": "Nanti",
        "published_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
    }
    await client.post(f"{API}/content/blog", json=future, headers=h)
    await client.post(
        f"{API}/content/blog", json={**body, "title": "Draf", "status": "draft"}, headers=h
    )
    public = (await client.get("/api/v1/content/blog")).json()
    assert [p["title"] for p in public["items"]] == ["Cara Memilih Camilan Anjing"]
    assert (await client.get(f"/api/v1/content/blog/{post['slug']}")).status_code == 200
    assert post["author_email"]  # staff see who wrote it...
    assert public["items"][0]["author_email"] is None  # ...the public never does
    one = (await client.get(f"/api/v1/content/blog/{post['slug']}")).json()
    assert one["author_email"] is None
    assert (await client.get("/api/v1/content/blog/nanti")).status_code == 404
    assert (await client.get("/api/v1/content/blog?tag=anjing")).json()["total"] == 1
    assert (await client.get("/api/v1/content/blog?tag=kucing")).json()["total"] == 0


async def test_blog_category_filter_and_facets(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    base = {"body": "<p>Isi</p>", "status": "published"}
    for title, category, tags in (
        ("Satu", "Tips", ["anjing", "makanan"]),
        ("Dua", "Tips", ["kucing"]),
        ("Tiga", "Berita", ["anjing"]),
    ):
        r = await client.post(
            f"{API}/content/blog",
            json={**base, "title": title, "category": category, "tags": tags},
            headers=h,
        )
        assert r.status_code == 201, r.text
    await client.post(
        f"{API}/content/blog",
        json={**base, "title": "Draf", "category": "Rahasia", "status": "draft"},
        headers=h,
    )
    by_cat = (await client.get("/api/v1/content/blog?category=tips")).json()
    assert sorted(p["title"] for p in by_cat["items"]) == ["Dua", "Satu"]
    facets = (await client.get("/api/v1/content/blog/facets")).json()
    assert facets["categories"] == [
        {"name": "Tips", "count": 2},
        {"name": "Berita", "count": 1},
    ]  # drafts never show up
    assert facets["tags"][0] == {"name": "anjing", "count": 2}


async def test_faq_pages_and_settings(client: httpx.AsyncClient, session: AsyncSession) -> None:
    h = bearer(await superadmin(session))
    await client.post(
        f"{API}/content/faq",
        json={"question": "Berapa lama pengiriman?", "answer": "<p>1-3 hari</p>"},
        headers=h,
    )
    await client.post(
        f"{API}/content/faq",
        json={"question": "Tersembunyi?", "answer": "x", "is_active": False},
        headers=h,
    )
    assert [f["question"] for f in (await client.get("/api/v1/content/faq")).json()] == [
        "Berapa lama pengiriman?"
    ]

    page = {"slug": "tentang-kami", "title": "Tentang Kami", "body": "<h2>Kami</h2>"}
    created = (await client.post(f"{API}/content/pages", json=page, headers=h)).json()
    assert (
        await client.get("/api/v1/content/pages/tentang-kami")
    ).status_code == 404  # unpublished
    await client.put(
        f"{API}/content/pages/{created['id']}", json={**page, "is_published": True}, headers=h
    )
    assert (await client.get("/api/v1/content/pages/tentang-kami")).json()[
        "title"
    ] == "Tentang Kami"
    assert (await client.post(f"{API}/content/pages", json=page, headers=h)).json()["error"][
        "code"
    ] == "SLUG_TAKEN"

    settings = {
        "whatsapp": "6281234567890",
        "phone": "+6281234567890",
        "ga4_measurement_id": "G-ABC123",
        "origin": {
            "street": "Jl. Kenanga 5",
            "district": "Bekasi Barat",
            "city": "Bekasi",
            "province": "Jawa Barat",
            "district_id": "1234",
            "postal_code": "17134",
        },
        "social": {"instagram": "https://instagram.com/petshop"},
    }
    r = await client.put(f"{API}/content/settings", json=settings, headers=h)
    assert r.status_code == 200, r.text
    bad = await client.put(f"{API}/content/settings", json={"whatsapp": "08123"}, headers=h)
    assert bad.status_code == 422
    public = (await client.get("/api/v1/content/settings")).json()
    assert public["whatsapp"] == "6281234567890" and public["city"] == "Bekasi"
    assert public["address"] == "Bekasi Barat, Bekasi, Jawa Barat"  # never the street
    assert "district_id" not in public and "origin" not in public


async def test_content_permission(client: httpx.AsyncClient, session: AsyncSession) -> None:
    reader = await staff(session, {"content": ["view"]})
    h = bearer(reader)
    assert (await client.get(f"{API}/content/faq", headers=h)).status_code == 200
    assert (
        await client.post(
            f"{API}/content/faq", json={"question": "Boleh?", "answer": "x"}, headers=h
        )
    ).status_code == 403


# ---------------------------------------------------------------- Beranda hero photo


async def test_hero_photo_needs_a_wide_enough_image(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    ok = await upload(client, h, image_bytes("JPEG", (1600, 700)), "hero", "h.jpg")
    assert ok.status_code == 201, ok.text
    assert ok.json()["purpose"] == "hero"
    for size in ((1100, 700), (2000, 400)):
        r = await upload(client, h, image_bytes("JPEG", size), "hero", "h.jpg")
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "IMAGE_TOO_SMALL"


async def test_hero_photo_reaches_the_homepage_and_falls_back(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    home = (await client.get("/api/v1/content/home")).json()
    assert home["hero_image"] is None
    assert home["hero_alt"] == "Anjing dan kucing peliharaan yang sehat dan bahagia"

    hero = (await upload(client, h, image_bytes("JPEG", (2400, 1000)), "hero", "h.jpg")).json()
    current = (await client.get(f"{API}/content/settings", headers=h)).json()
    assert current["home_hero_image"] is None
    data = {**current["data"], "home_hero_image": hero["id"], "home_hero_alt": "Kucing oranye"}
    saved = await client.put(f"{API}/content/settings", json=data, headers=h)
    assert saved.status_code == 200, saved.text
    assert saved.json()["home_hero_image"]["id"] == hero["id"]

    r = await client.get("/api/v1/content/home")
    assert r.headers["cache-control"].startswith("public")
    home = r.json()
    assert home["hero_alt"] == "Kucing oranye"
    assert (home["hero_image"]["width"], home["hero_image"]["height"]) == (2400, 1000)
    assert sorted(home["hero_image"]["urls"], key=int) == ["400", "800", "1600"]

    # Blank alt falls back to the default; removing the photo brings back the plain hero.
    data |= {"home_hero_image": None, "home_hero_alt": ""}
    assert (await client.put(f"{API}/content/settings", json=data, headers=h)).status_code == 200
    home = (await client.get("/api/v1/content/home")).json()
    assert home["hero_image"] is None
    assert home["hero_alt"] == "Anjing dan kucing peliharaan yang sehat dan bahagia"


async def test_hero_photo_must_be_a_hero_image(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    h = bearer(await superadmin(session))
    banner = (await upload(client, h, image_bytes(), "banner")).json()["id"]
    r = await client.put(f"{API}/content/settings", json={"home_hero_image": banner}, headers=h)
    assert r.json()["error"]["code"] == "WRONG_MEDIA_PURPOSE"
    missing = {"home_hero_image": "0190a0b0-0000-7000-8000-000000000000"}
    r = await client.put(f"{API}/content/settings", json=missing, headers=h)
    assert r.status_code == 404


async def test_hero_photo_in_use_cant_be_deleted(
    client: httpx.AsyncClient, session: AsyncSession, storage: MemoryStorage
) -> None:
    h = bearer(await superadmin(session))
    hero = (await upload(client, h, image_bytes(), "hero")).json()["id"]
    await client.put(f"{API}/content/settings", json={"home_hero_image": hero}, headers=h)
    r = await client.delete(f"{API}/media/{hero}", headers=h)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "MEDIA_IN_USE"
    await client.put(f"{API}/content/settings", json={"home_hero_image": None}, headers=h)
    assert (await client.delete(f"{API}/media/{hero}", headers=h)).status_code == 204
    assert storage.objects == {}


async def test_hero_photo_needs_content_update(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await superadmin(session)
    creator = bearer(await staff(session, {"content": ["view", "create"]}))
    assert (await upload(client, creator, image_bytes(), "hero")).status_code == 403
    editor = bearer(await staff(session, {"content": ["update"]}, email="cms@toko.id"))
    assert (await upload(client, editor, image_bytes(), "hero")).status_code == 201
