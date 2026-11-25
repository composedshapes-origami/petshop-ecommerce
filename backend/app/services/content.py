"""Content (A11): banners, blog posts, FAQ, static pages, store settings, the Beranda hero.

Only published / active / in-window rows reach the public endpoints (R22, D29).
Flush only; AuditDep commits admin writes (D27).
"""

import uuid
from datetime import datetime

from sqlalchemy import func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.core.text import slugify
from app.integrations.storage import ObjectStorage
from app.models.auth import User
from app.models.base import utcnow
from app.models.content import Banner, BlogPost, Faq, Media, Page, StoreSettings
from app.schemas.common import PageParams
from app.schemas.content import (
    DEFAULT_HERO_ALT,
    BannerIn,
    BannerRead,
    BlogPostIn,
    BlogPostRead,
    HomeContent,
    MediaRead,
    StoreSettingsData,
    StoreSettingsRead,
)
from app.services import media as media_service

# ---------------------------------------------------------------- banners


def _live_window(starts: datetime | None, ends: datetime | None, now: datetime) -> bool:
    return (starts is None or starts <= now) and (ends is None or now < ends)


async def banner_read(session: AsyncSession, storage: ObjectStorage, b: Banner) -> BannerRead:
    image = await session.get(Media, b.image_id)
    mobile = await session.get(Media, b.mobile_image_id) if b.mobile_image_id else None
    assert image is not None  # FK RESTRICT
    return BannerRead(
        **b.model_dump(exclude={"image_id", "mobile_image_id", "placement"}),
        placement=b.placement,  # pyright: ignore[reportArgumentType]
        image=media_service.media_read(image, storage),
        mobile_image=media_service.media_read(mobile, storage) if mobile else None,
        is_live=b.is_active and _live_window(b.starts_at, b.ends_at, utcnow()),
    )


async def get_banner(session: AsyncSession, banner_id: uuid.UUID) -> Banner:
    b = await session.get(Banner, banner_id)
    if b is None:
        raise AppError("NOT_FOUND", "Banner tidak ditemukan.", 404)
    return b


async def save_banner(
    session: AsyncSession, body: BannerIn, banner: Banner | None = None
) -> Banner:
    ids = [body.image_id, *([body.mobile_image_id] if body.mobile_image_id else [])]
    await media_service.require_media(session, ids, "banner")
    if banner is None:
        banner = Banner(**body.model_dump())
        session.add(banner)
    else:
        for k, v in body.model_dump().items():
            setattr(banner, k, v)
        banner.updated_at = utcnow()
    await session.flush()
    return banner


async def list_banners(session: AsyncSession, *, live_only: bool = False) -> list[Banner]:
    stmt = select(Banner).order_by(
        col(Banner.placement), col(Banner.position), col(Banner.created_at)
    )
    if live_only:
        now = utcnow()
        stmt = stmt.where(
            col(Banner.is_active),
            or_(col(Banner.starts_at).is_(None), col(Banner.starts_at) <= now),
            or_(col(Banner.ends_at).is_(None), col(Banner.ends_at) > now),
        )
    return list((await session.exec(stmt)).all())


# ---------------------------------------------------------------- blog


async def post_read(session: AsyncSession, storage: ObjectStorage, p: BlogPost) -> BlogPostRead:
    cover = await session.get(Media, p.cover_id) if p.cover_id else None
    author = await session.get(User, p.author_id) if p.author_id else None
    now = utcnow()
    return BlogPostRead(
        **p.model_dump(exclude={"cover_id", "author_id", "deleted_at", "status", "tags"}),
        status=p.status,  # pyright: ignore[reportArgumentType]
        tags=list(p.tags),
        cover=media_service.media_read(cover, storage) if cover else None,
        is_live=p.status == "published" and p.published_at is not None and p.published_at <= now,
        author_email=author.email if author else None,
    )


async def get_post(session: AsyncSession, post_id: uuid.UUID) -> BlogPost:
    p = await session.get(BlogPost, post_id)
    if p is None or p.deleted_at is not None:
        raise AppError("NOT_FOUND", "Artikel tidak ditemukan.", 404)
    return p


async def _post_slug(
    session: AsyncSession, wanted: str | None, title: str, except_id: uuid.UUID | None
) -> str:
    if wanted:
        stmt = select(BlogPost.id).where(BlogPost.slug == wanted)
        if except_id:
            stmt = stmt.where(BlogPost.id != except_id)
        if (await session.exec(stmt)).first():
            raise AppError("SLUG_TAKEN", "Slug sudah dipakai.", 409)
        return wanted
    base, slug, n = slugify(title), slugify(title), 1
    while (await session.exec(select(BlogPost.id).where(BlogPost.slug == slug))).first():
        n += 1
        slug = f"{base[:110]}-{n}"
    return slug


async def save_post(
    session: AsyncSession, body: BlogPostIn, user_id: uuid.UUID, post: BlogPost | None = None
) -> BlogPost:
    if body.cover_id:
        await media_service.require_media(session, [body.cover_id], "blog")
    data = body.model_dump(exclude={"slug"})
    if body.status == "published" and data["published_at"] is None:
        data["published_at"] = post.published_at if post and post.published_at else utcnow()
    if post is None:
        post = BlogPost(
            **data, slug=await _post_slug(session, body.slug, body.title, None), author_id=user_id
        )
        session.add(post)
    else:
        if body.slug and body.slug != post.slug:
            post.slug = await _post_slug(session, body.slug, body.title, post.id)
        for k, v in data.items():
            setattr(post, k, v)
        post.updated_at = utcnow()
    await session.flush()
    return post


async def list_posts(
    session: AsyncSession,
    page: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    category: str | None = None,
    live_only: bool = False,
) -> tuple[list[BlogPost], int]:
    stmt = select(BlogPost).where(col(BlogPost.deleted_at).is_(None))
    if q:
        from app.core.text import like_pattern

        stmt = stmt.where(col(BlogPost.title).ilike(like_pattern(q), escape="\\"))
    if status:
        stmt = stmt.where(BlogPost.status == status)
    if tag:
        stmt = stmt.where(col(BlogPost.tags).contains([tag.lower()]))
    if category:
        stmt = stmt.where(func.lower(col(BlogPost.category)) == category.lower())
    if live_only:
        stmt = stmt.where(BlogPost.status == "published", col(BlogPost.published_at) <= utcnow())
    total = (await session.exec(select(func.count()).select_from(stmt.subquery()))).one()
    order = (
        col(BlogPost.published_at).desc().nulls_first()
        if not live_only
        else col(BlogPost.published_at).desc()
    )
    rows = (
        await session.exec(
            stmt.order_by(order, col(BlogPost.created_at).desc())
            .offset(page.offset)
            .limit(page.page_size)
        )
    ).all()
    return list(rows), total


async def delete_post(session: AsyncSession, p: BlogPost) -> None:
    p.deleted_at, p.status, p.updated_at = utcnow(), "draft", utcnow()
    await session.flush()


# ---------------------------------------------------------------- FAQ, pages


async def get_faq(session: AsyncSession, faq_id: uuid.UUID) -> Faq:
    f = await session.get(Faq, faq_id)
    if f is None:
        raise AppError("NOT_FOUND", "FAQ tidak ditemukan.", 404)
    return f


async def list_faqs(session: AsyncSession, *, active_only: bool = False) -> list[Faq]:
    stmt = select(Faq).order_by(col(Faq.group), col(Faq.position), col(Faq.created_at))
    if active_only:
        stmt = stmt.where(col(Faq.is_active))
    return list((await session.exec(stmt)).all())


async def get_page(session: AsyncSession, page_id: uuid.UUID) -> Page:
    p = await session.get(Page, page_id)
    if p is None:
        raise AppError("NOT_FOUND", "Halaman tidak ditemukan.", 404)
    return p


async def page_slug_free(session: AsyncSession, slug: str, except_id: uuid.UUID | None) -> None:
    stmt = select(Page.id).where(Page.slug == slug)
    if except_id:
        stmt = stmt.where(Page.id != except_id)
    if (await session.exec(stmt)).first():
        raise AppError("SLUG_TAKEN", "Slug sudah dipakai.", 409)


# ---------------------------------------------------------------- settings


async def get_settings_row(session: AsyncSession) -> StoreSettings:
    row = await session.get(StoreSettings, 1)
    if row is None:
        row = StoreSettings(id=1, data=StoreSettingsData().model_dump())
        session.add(row)
        await session.flush()
    return row


async def _hero_read(
    session: AsyncSession, storage: ObjectStorage, data: StoreSettingsData
) -> MediaRead | None:
    if data.home_hero_image is None:
        return None
    m = await session.get(Media, data.home_hero_image)
    # Deleting it is refused while it's set (media.usage), so None means a stale id: show nothing.
    return media_service.media_read(m, storage) if m else None


async def settings_read(
    session: AsyncSession, row: StoreSettings, storage: ObjectStorage | None = None
) -> StoreSettingsRead:
    """With `storage`, the hero photo comes back as a full MediaRead (admin)."""
    who = await session.get(User, row.updated_by) if row.updated_by else None
    data = StoreSettingsData.model_validate(row.data)
    return StoreSettingsRead(
        data=data,
        home_hero_image=await _hero_read(session, storage, data) if storage else None,
        updated_at=row.updated_at,
        updated_by_email=who.email if who else None,
    )


async def home_content(session: AsyncSession, storage: ObjectStorage) -> HomeContent:
    data = StoreSettingsData.model_validate((await get_settings_row(session)).data)
    return HomeContent(
        hero_image=await _hero_read(session, storage, data),
        hero_alt=data.home_hero_alt or DEFAULT_HERO_ALT,
    )


async def save_settings(
    session: AsyncSession, data: StoreSettingsData, user_id: uuid.UUID
) -> StoreSettings:
    if data.home_hero_image is not None:
        await media_service.require_media(session, [data.home_hero_image], "hero")
    row = await get_settings_row(session)
    row.data = data.model_dump(mode="json")
    row.updated_by, row.updated_at = user_id, utcnow()
    await session.flush()
    return row


def _by_use(counts: dict[str, int]) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


async def blog_facets(session: AsyncSession) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """Categories and tags of live posts with their counts, most used first."""
    posts = await session.exec(
        select(BlogPost).where(
            col(BlogPost.deleted_at).is_(None),
            BlogPost.status == "published",
            col(BlogPost.published_at) <= utcnow(),
        )
    )
    cats: dict[str, int] = {}
    tags: dict[str, int] = {}
    for post in posts.all():
        if post.category:
            cats[post.category] = cats.get(post.category, 0) + 1
        for tag in post.tags:
            tags[tag] = tags.get(tag, 0) + 1
    return _by_use(cats), _by_use(tags)[:20]
