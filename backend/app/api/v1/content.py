"""Public content for the storefront (A11, R22, D29): only what's live."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlmodel import col, select

from app.core.db import SessionDep
from app.core.errors import AppError
from app.integrations.email import EmailSender, get_email_sender
from app.integrations.storage import ObjectStorage, get_storage
from app.models.base import utcnow
from app.models.content import BlogPost, Page
from app.schemas.common import Page as PageOf
from app.schemas.common import PageParams
from app.schemas.contact import ContactIn
from app.schemas.content import (
    BannerRead,
    BlogCount,
    BlogFacets,
    BlogPostRead,
    FaqRead,
    HomeContent,
    PageRead,
    PublicStoreSettings,
    SitemapEntry,
)
from app.services import contact as contact_service
from app.services import content as content_service
from app.services import sitemap as sitemap_service

router = APIRouter(prefix="/content", tags=["content"])

StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
CACHE = "public, max-age=0, s-maxage=60, stale-while-revalidate=300"


async def _public_post(session: SessionDep, storage: ObjectStorage, post: BlogPost) -> BlogPostRead:
    """A post as the public sees it: never the staff author's email (D29)."""
    read = await content_service.post_read(session, storage, post)
    return read.model_copy(update={"author_email": None})


@router.get(
    "/banners",
    response_model=list[BannerRead],
    status_code=200,
    summary="Live banners",
    name="list_banners",
)
async def list_banners(
    session: SessionDep, storage: StorageDep, response: Response
) -> list[BannerRead]:
    response.headers["Cache-Control"] = CACHE
    return [
        await content_service.banner_read(session, storage, b)
        for b in await content_service.list_banners(session, live_only=True)
    ]


@router.get(
    "/home",
    response_model=HomeContent,
    status_code=200,
    summary="Beranda content: the hero photo",
    name="get_home",
)
async def get_home(session: SessionDep, storage: StorageDep, response: Response) -> HomeContent:
    response.headers["Cache-Control"] = CACHE
    return await content_service.home_content(session, storage)


@router.get(
    "/blog",
    response_model=PageOf[BlogPostRead],
    status_code=200,
    summary="Published posts",
    name="list_posts",
)
async def list_posts(
    session: SessionDep,
    storage: StorageDep,
    response: Response,
    q: Annotated[PageParams, Query()],
    tag: str | None = None,
    category: str | None = None,
) -> PageOf[BlogPostRead]:
    response.headers["Cache-Control"] = CACHE
    rows, total = await content_service.list_posts(
        session, q, tag=tag, category=category, live_only=True
    )
    return PageOf(
        items=[await _public_post(session, storage, p) for p in rows],
        total=total,
        page=q.page,
        page_size=q.page_size,
    )


@router.get(
    "/blog/facets",
    response_model=BlogFacets,
    status_code=200,
    summary="Blog categories and tags with counts",
    name="get_blog_facets",
)
async def get_blog_facets(session: SessionDep, response: Response) -> BlogFacets:
    response.headers["Cache-Control"] = CACHE
    cats, tags = await content_service.blog_facets(session)
    return BlogFacets(
        categories=[BlogCount(name=n, count=c) for n, c in cats],
        tags=[BlogCount(name=n, count=c) for n, c in tags],
    )


@router.get(
    "/blog/{slug}",
    response_model=BlogPostRead,
    status_code=200,
    summary="One published post",
    name="get_post",
)
async def get_post(
    session: SessionDep, storage: StorageDep, response: Response, slug: str
) -> BlogPostRead:
    post = (
        await session.exec(
            select(BlogPost).where(
                BlogPost.slug == slug,
                BlogPost.status == "published",
                col(BlogPost.published_at) <= utcnow(),
                col(BlogPost.deleted_at).is_(None),
            )
        )
    ).first()
    if post is None:
        raise AppError("NOT_FOUND", "Artikel tidak ditemukan.", 404)
    response.headers["Cache-Control"] = CACHE
    return await _public_post(session, storage, post)


@router.get(
    "/faq", response_model=list[FaqRead], status_code=200, summary="Active FAQ", name="list_faqs"
)
async def list_faqs(session: SessionDep, response: Response) -> list[FaqRead]:
    response.headers["Cache-Control"] = CACHE
    return [
        FaqRead.model_validate(f)
        for f in await content_service.list_faqs(session, active_only=True)
    ]


@router.get(
    "/pages/{slug}",
    response_model=PageRead,
    status_code=200,
    summary="A published page",
    name="get_page",
)
async def get_page(session: SessionDep, response: Response, slug: str) -> PageRead:
    page = (
        await session.exec(select(Page).where(Page.slug == slug, col(Page.is_published)))
    ).first()
    if page is None:
        raise AppError("NOT_FOUND", "Halaman tidak ditemukan.", 404)
    response.headers["Cache-Control"] = CACHE
    return PageRead.model_validate(page)


@router.get(
    "/settings",
    response_model=PublicStoreSettings,
    status_code=200,
    summary="Public store settings",
    name="get_settings",
)
async def get_settings(session: SessionDep, response: Response) -> PublicStoreSettings:
    read = await content_service.settings_read(
        session, await content_service.get_settings_row(session)
    )
    d = read.data
    response.headers["Cache-Control"] = CACHE
    return PublicStoreSettings(
        contact_email=d.contact_email,
        phone=d.phone,
        whatsapp=d.whatsapp,
        whatsapp_message=d.whatsapp_message,
        business_hours=d.business_hours,
        city=d.origin.city,
        # Area only: the shipping origin can be a home, so the street never goes public.
        address=", ".join(
            part
            for part in (
                d.origin.district,
                d.origin.city,
                d.origin.province,
            )
            if part
        ),
        social=d.social,
        ga4_measurement_id=d.ga4_measurement_id,
        meta_pixel_id=d.meta_pixel_id,
        google_site_verification=d.google_site_verification,
    )


@router.get(
    "/sitemap",
    response_model=list[SitemapEntry],
    status_code=200,
    summary="Public URLs for /sitemap.xml (M1)",
    name="sitemap",
)
async def sitemap(session: SessionDep, response: Response) -> list[SitemapEntry]:
    response.headers["Cache-Control"] = CACHE
    return await sitemap_service.entries(session)


@router.post(
    "/contact",
    status_code=202,
    summary="Send a message from the contact form (P12)",
    name="send_contact",
)
async def send_contact(
    body: ContactIn,
    request: Request,
    session: SessionDep,
    sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> Response:
    ip = request.client.host if request.client else None
    await contact_service.submit(session, sender, body, ip)
    return Response(status_code=202)
