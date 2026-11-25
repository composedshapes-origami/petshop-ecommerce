"""Image uploads (D18, D30).

Only JPEG, PNG and WebP are accepted (no SVG, GIF or anything else), EXIF
rotation is applied and all metadata dropped, and the original file is never
stored or served: we keep WebP copies at 400, 800 and 1600 px wide (never
upscaled). Pillow work runs in a thread (coding_style.md).
"""

import hashlib
import io
import uuid
from dataclasses import dataclass

import anyio
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlmodel import col, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.integrations.storage import ObjectStorage
from app.models.base import utcnow
from app.models.brand import BrandVersion
from app.models.catalog import ProductVariant
from app.models.content import Banner, BlogPost, Media, ProductImage, StoreSettings
from app.schemas.common import PageParams
from app.schemas.content import MediaRead

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
WIDTHS = (400, 800, 1600)
MIN_SIDE = 100  # brand logos: width only, since a wordmark can be wide and short
HERO_MIN = (1200, 500)  # the homepage hero photo spans the page: at least 1200 x 500
MAX_PIXELS = 40_000_000  # ~ 8000 x 5000; larger is refused (decompression bombs)
WEBP_QUALITY = 82


@dataclass(frozen=True)
class Processed:
    width: int
    height: int
    original_format: str
    variants: list[tuple[int, bytes]]


def process_image(data: bytes, purpose: str = "product") -> Processed:
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format or ""
            probe.verify()
        if fmt not in ALLOWED_FORMATS:
            raise AppError(
                "UNSUPPORTED_IMAGE", "Gunakan gambar JPG, PNG, atau WebP.", 422, {"format": fmt}
            )
        with Image.open(io.BytesIO(data)) as raw:
            img = ImageOps.exif_transpose(raw)
            img.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise AppError(
            "UNSUPPORTED_IMAGE", "File ini bukan gambar yang bisa dipakai.", 422
        ) from exc
    if purpose == "hero":
        if img.width < HERO_MIN[0] or img.height < HERO_MIN[1]:
            raise AppError(
                "IMAGE_TOO_SMALL",
                f"Foto beranda minimal {HERO_MIN[0]} x {HERO_MIN[1]} px.",
                422,
                {"min_width": HERO_MIN[0], "min_height": HERO_MIN[1]},
            )
    elif (img.width if purpose == "brand" else min(img.size)) < MIN_SIDE:
        raise AppError("IMAGE_TOO_SMALL", f"Gambar minimal {MIN_SIDE} px.", 422)
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    img = img.convert("RGBA" if has_alpha else "RGB")

    variants: list[tuple[int, bytes]] = []
    targets = [w for w in WIDTHS if w < img.width] + [min(img.width, WIDTHS[-1])]
    for w in sorted(set(targets)):
        copy = img.copy()
        copy.thumbnail((w, w * 10), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        copy.save(buf, "WEBP", quality=WEBP_QUALITY, method=4)  # no exif=: metadata is dropped
        variants.append((copy.width, buf.getvalue()))
    return Processed(img.width, img.height, fmt, variants)


def media_read(m: Media, storage: ObjectStorage) -> MediaRead:
    urls = {str(s["w"]): storage.public_url(s["key"]) for s in m.sizes}
    largest = m.sizes[-1]
    return MediaRead(
        id=m.id,
        purpose=m.purpose,  # pyright: ignore[reportArgumentType]
        width=m.width,
        height=m.height,
        alt=m.alt,
        urls=urls,
        src=storage.public_url(largest["key"]),
        created_at=m.created_at,
    )


async def upload(
    session: AsyncSession,
    storage: ObjectStorage,
    data: bytes,
    *,
    purpose: str,
    alt: str,
    user_id: uuid.UUID,
) -> Media:
    processed = await anyio.to_thread.run_sync(process_image, data, purpose)
    media_id = uuid.uuid7()
    sizes: list[dict[str, object]] = []
    for w, blob in processed.variants:
        key = f"media/{media_id}/{w}.webp"
        await storage.put(key, blob, "image/webp")
        sizes.append({"w": w, "key": key, "bytes": len(blob)})
    m = Media(
        id=media_id,
        purpose=purpose,
        width=processed.width,
        height=processed.height,
        sizes=sizes,
        original_format=processed.original_format,
        sha256=hashlib.sha256(data).hexdigest(),
        alt=alt,
        created_by=user_id,
    )
    session.add(m)
    await session.flush()
    return m


async def get_media(session: AsyncSession, media_id: uuid.UUID) -> Media:
    m = await session.get(Media, media_id)
    if m is None:
        raise AppError("NOT_FOUND", "Gambar tidak ditemukan.", 404)
    return m


async def require_media(session: AsyncSession, ids: list[uuid.UUID], purpose: str) -> None:
    if not ids:
        return
    rows = (await session.exec(select(Media).where(col(Media.id).in_(ids)))).all()
    found = {m.id: m for m in rows}
    missing = [str(i) for i in ids if i not in found]
    if missing:
        raise AppError("NOT_FOUND", "Gambar tidak ditemukan.", 404, {"media": missing})
    wrong = [str(m.id) for m in rows if m.purpose != purpose]
    if wrong:
        raise AppError(
            "WRONG_MEDIA_PURPOSE", f"Gambar ini bukan untuk {purpose}.", 422, {"media": wrong}
        )


async def usage(session: AsyncSession, media_id: uuid.UUID) -> int:
    checks = [
        select(func.count()).select_from(ProductImage).where(ProductImage.media_id == media_id),
        select(func.count()).select_from(ProductVariant).where(ProductVariant.image_id == media_id),
        select(func.count())
        .select_from(Banner)
        .where((col(Banner.image_id) == media_id) | (col(Banner.mobile_image_id) == media_id)),
        select(func.count()).select_from(BlogPost).where(BlogPost.cover_id == media_id),
        # Archived versions count too: "Pulihkan" can bring them back (D31).
        select(func.count())
        .select_from(BrandVersion)
        .where(
            (col(BrandVersion.data)["logo"].astext == str(media_id))
            | (col(BrandVersion.data)["logo_inverse"].astext == str(media_id))
        ),
        # The homepage hero photo (A11) lives in the store settings JSON.
        select(func.count())
        .select_from(StoreSettings)
        .where(col(StoreSettings.data)["home_hero_image"].astext == str(media_id)),
    ]
    return sum([(await session.exec(c)).one() for c in checks])


async def delete_media(session: AsyncSession, storage: ObjectStorage, m: Media) -> None:
    if await usage(session, m.id):
        raise AppError("MEDIA_IN_USE", "Gambar masih dipakai. Lepaskan dulu.", 409)
    keys = [str(s["key"]) for s in m.sizes]
    await session.delete(m)
    await session.flush()
    await storage.delete(keys)


async def list_media(
    session: AsyncSession, page: PageParams, purpose: str | None
) -> tuple[list[Media], int]:
    stmt = select(Media)
    if purpose:
        stmt = stmt.where(Media.purpose == purpose)
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    rows = (
        await session.exec(
            stmt.order_by(col(Media.created_at).desc()).offset(page.offset).limit(page.page_size)
        )
    ).all()
    return list(rows), total


async def set_alt(session: AsyncSession, m: Media, alt: str) -> Media:
    m.alt, m.updated_at = alt, utcnow()
    await session.flush()
    return m
