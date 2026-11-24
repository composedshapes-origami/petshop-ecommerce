"""Admin: content (A11). Permission key `content`."""

import uuid
from dataclasses import asdict
from typing import Annotated

from fastapi import Depends, Query, Response
from sqlmodel import col, select

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.integrations.midtrans import PaymentGateway, get_payment_gateway
from app.integrations.storage import ObjectStorage, get_storage
from app.models.auth import User
from app.models.content import Faq, Page, PostStatus
from app.schemas.common import Page as PageOf
from app.schemas.common import PageParams
from app.schemas.content import (
    BannerIn,
    BannerRead,
    BlogPostIn,
    BlogPostRead,
    FaqIn,
    FaqRead,
    PageIn,
    PageRead,
    PaymentCheckRead,
    StoreSettingsData,
    StoreSettingsRead,
)
from app.services import content as content_service

router = admin_router("/content", "admin-content")

CanList = Annotated[User, Depends(require_permission("content", "list"))]
CanView = Annotated[User, Depends(require_permission("content", "view"))]
CanCreate = Annotated[User, Depends(require_permission("content", "create"))]
CanUpdate = Annotated[User, Depends(require_permission("content", "update"))]
CanDelete = Annotated[User, Depends(require_permission("content", "delete"))]
StorageDep = Annotated[ObjectStorage, Depends(get_storage)]


# ---------------------------------------------------------------- banners


@router.get(
    "/banners",
    response_model=list[BannerRead],
    status_code=200,
    summary="All banners",
    name="list_banners",
)
async def list_banners(session: SessionDep, _: CanList, storage: StorageDep) -> list[BannerRead]:
    return [
        await content_service.banner_read(session, storage, b)
        for b in await content_service.list_banners(session)
    ]


@router.post(
    "/banners",
    response_model=BannerRead,
    status_code=201,
    summary="Create a banner",
    name="create_banner",
)
async def create_banner(
    session: SessionDep, _: CanCreate, audit: AuditDep, storage: StorageDep, body: BannerIn
) -> BannerRead:
    b = await content_service.save_banner(session, body)
    audit.record("banner", b.id, after=body.model_dump(mode="json"))
    return await content_service.banner_read(session, storage, b)


@router.put(
    "/banners/{banner_id}",
    response_model=BannerRead,
    status_code=200,
    summary="Update a banner",
    name="update_banner",
)
async def update_banner(
    session: SessionDep,
    _: CanUpdate,
    audit: AuditDep,
    storage: StorageDep,
    banner_id: uuid.UUID,
    body: BannerIn,
) -> BannerRead:
    b = await content_service.get_banner(session, banner_id)
    before = BannerIn.model_validate(b.model_dump()).model_dump(mode="json")
    await content_service.save_banner(session, body, b)
    audit.record("banner", b.id, before=before, after=body.model_dump(mode="json"))
    return await content_service.banner_read(session, storage, b)


@router.delete(
    "/banners/{banner_id}", status_code=204, summary="Delete a banner", name="delete_banner"
)
async def delete_banner(
    session: SessionDep, _: CanDelete, audit: AuditDep, banner_id: uuid.UUID
) -> Response:
    b = await content_service.get_banner(session, banner_id)
    audit.record("banner", b.id, before={"title": b.title})
    await session.delete(b)
    await session.flush()
    return Response(status_code=204)


# ---------------------------------------------------------------- blog


class PostFilters(PageParams):
    q: str | None = None
    status: PostStatus | None = None
    tag: str | None = None


@router.get(
    "/blog",
    response_model=PageOf[BlogPostRead],
    status_code=200,
    summary="Blog posts",
    name="list_posts",
)
async def list_posts(
    session: SessionDep, _: CanList, storage: StorageDep, q: Annotated[PostFilters, Query()]
) -> PageOf[BlogPostRead]:
    rows, total = await content_service.list_posts(session, q, q=q.q, status=q.status, tag=q.tag)
    items = [await content_service.post_read(session, storage, p) for p in rows]
    return PageOf(items=items, total=total, page=q.page, page_size=q.page_size)


@router.post(
    "/blog",
    response_model=BlogPostRead,
    status_code=201,
    summary="Write a post",
    name="create_post",
)
async def create_post(
    session: SessionDep, user: CanCreate, audit: AuditDep, storage: StorageDep, body: BlogPostIn
) -> BlogPostRead:
    p = await content_service.save_post(session, body, user.id)
    audit.record("blog_post", p.id, after={"title": p.title, "slug": p.slug, "status": p.status})
    return await content_service.post_read(session, storage, p)


@router.get(
    "/blog/{post_id}",
    response_model=BlogPostRead,
    status_code=200,
    summary="One post",
    name="get_post",
)
async def get_post(
    session: SessionDep, _: CanView, audit: AuditDep, storage: StorageDep, post_id: uuid.UUID
) -> BlogPostRead:
    p = await content_service.get_post(session, post_id)
    audit.record("blog_post", p.id)
    return await content_service.post_read(session, storage, p)


@router.put(
    "/blog/{post_id}",
    response_model=BlogPostRead,
    status_code=200,
    summary="Update a post",
    name="update_post",
)
async def update_post(
    session: SessionDep,
    user: CanUpdate,
    audit: AuditDep,
    storage: StorageDep,
    post_id: uuid.UUID,
    body: BlogPostIn,
) -> BlogPostRead:
    p = await content_service.get_post(session, post_id)
    before = {"title": p.title, "slug": p.slug, "status": p.status, "published_at": p.published_at}
    await content_service.save_post(session, body, user.id, p)
    audit.record(
        "blog_post",
        p.id,
        before=before,
        after={
            "title": p.title,
            "slug": p.slug,
            "status": p.status,
            "published_at": p.published_at,
        },
    )
    return await content_service.post_read(session, storage, p)


@router.delete(
    "/blog/{post_id}", status_code=204, summary="Delete a post (soft)", name="delete_post"
)
async def delete_post(
    session: SessionDep, _: CanDelete, audit: AuditDep, post_id: uuid.UUID
) -> Response:
    p = await content_service.get_post(session, post_id)
    audit.record("blog_post", p.id, before={"title": p.title})
    await content_service.delete_post(session, p)
    return Response(status_code=204)


# ---------------------------------------------------------------- FAQ


@router.get(
    "/faq",
    response_model=list[FaqRead],
    status_code=200,
    summary="All FAQ entries",
    name="list_faqs",
)
async def list_faqs(session: SessionDep, _: CanList) -> list[FaqRead]:
    return [FaqRead.model_validate(f) for f in await content_service.list_faqs(session)]


@router.post(
    "/faq", response_model=FaqRead, status_code=201, summary="Add an FAQ entry", name="create_faq"
)
async def create_faq(session: SessionDep, _: CanCreate, audit: AuditDep, body: FaqIn) -> FaqRead:
    f = Faq(**body.model_dump())
    session.add(f)
    await session.flush()
    audit.record("faq", f.id, after={"question": f.question})
    return FaqRead.model_validate(f)


@router.put(
    "/faq/{faq_id}",
    response_model=FaqRead,
    status_code=200,
    summary="Update an FAQ entry",
    name="update_faq",
)
async def update_faq(
    session: SessionDep, _: CanUpdate, audit: AuditDep, faq_id: uuid.UUID, body: FaqIn
) -> FaqRead:
    f = await content_service.get_faq(session, faq_id)
    before = FaqIn.model_validate(f.model_dump(include=set(FaqIn.model_fields))).model_dump()
    for k, v in body.model_dump().items():
        setattr(f, k, v)
    await session.flush()
    audit.record("faq", f.id, before=before, after=body)
    return FaqRead.model_validate(f)


@router.delete("/faq/{faq_id}", status_code=204, summary="Delete an FAQ entry", name="delete_faq")
async def delete_faq(
    session: SessionDep, _: CanDelete, audit: AuditDep, faq_id: uuid.UUID
) -> Response:
    f = await content_service.get_faq(session, faq_id)
    audit.record("faq", f.id, before={"question": f.question})
    await session.delete(f)
    await session.flush()
    return Response(status_code=204)


# ---------------------------------------------------------------- pages


@router.get(
    "/pages",
    response_model=list[PageRead],
    status_code=200,
    summary="Static pages",
    name="list_pages",
)
async def list_pages(session: SessionDep, _: CanList) -> list[PageRead]:
    rows = (await session.exec(select(Page).order_by(col(Page.slug)))).all()
    return [PageRead.model_validate(p) for p in rows]


@router.post(
    "/pages", response_model=PageRead, status_code=201, summary="Create a page", name="create_page"
)
async def create_page(session: SessionDep, _: CanCreate, audit: AuditDep, body: PageIn) -> PageRead:
    await content_service.page_slug_free(session, body.slug, None)
    p = Page(**body.model_dump())
    session.add(p)
    await session.flush()
    audit.record("page", p.id, after={"slug": p.slug, "title": p.title})
    return PageRead.model_validate(p)


@router.put(
    "/pages/{page_id}",
    response_model=PageRead,
    status_code=200,
    summary="Update a page",
    name="update_page",
)
async def update_page(
    session: SessionDep, _: CanUpdate, audit: AuditDep, page_id: uuid.UUID, body: PageIn
) -> PageRead:
    p = await content_service.get_page(session, page_id)
    await content_service.page_slug_free(session, body.slug, p.id)
    before = {"slug": p.slug, "title": p.title, "is_published": p.is_published}
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    await session.flush()
    audit.record(
        "page",
        p.id,
        before=before,
        after={"slug": p.slug, "title": p.title, "is_published": p.is_published},
    )
    return PageRead.model_validate(p)


@router.delete("/pages/{page_id}", status_code=204, summary="Delete a page", name="delete_page")
async def delete_page(
    session: SessionDep, _: CanDelete, audit: AuditDep, page_id: uuid.UUID
) -> Response:
    p = await content_service.get_page(session, page_id)
    audit.record("page", p.id, before={"slug": p.slug})
    await session.delete(p)
    await session.flush()
    return Response(status_code=204)


# ---------------------------------------------------------------- settings


@router.get(
    "/settings",
    response_model=StoreSettingsRead,
    status_code=200,
    summary="Store settings",
    name="get_settings",
)
async def get_settings(session: SessionDep, _: CanView, storage: StorageDep) -> StoreSettingsRead:
    return await content_service.settings_read(
        session, await content_service.get_settings_row(session), storage
    )


@router.put(
    "/settings",
    response_model=StoreSettingsRead,
    status_code=200,
    summary="Save store settings",
    name="update_settings",
)
async def update_settings(
    session: SessionDep,
    user: CanUpdate,
    audit: AuditDep,
    storage: StorageDep,
    body: StoreSettingsData,
) -> StoreSettingsRead:
    row = await content_service.get_settings_row(session)
    before = dict(row.data)
    row = await content_service.save_settings(session, body, user.id)
    audit.record("store_settings", "1", before=before, after=dict(row.data))
    return await content_service.settings_read(session, row, storage)


@router.post(
    "/settings/payment-check",
    response_model=PaymentCheckRead,
    status_code=200,
    summary="Check the Midtrans setup",
    name="check_payment",
)
async def check_payment(
    _: CanUpdate, gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)]
) -> PaymentCheckRead:
    """Says whether Midtrans accepts our server key and why it last refused a payment.
    Asks Midtrans about a made-up order id, so nothing is created or charged."""
    return PaymentCheckRead.model_validate(asdict(await gateway.check()))
