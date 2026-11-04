"""Admin: products and variants (A1, R1, R2). Permission key `products`."""

import uuid
from typing import Annotated

from fastapi import Depends, Query, Response

from app.api.v1.admin import admin_router
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.permissions import require_permission
from app.integrations.storage import ObjectStorage, get_storage
from app.models.auth import User
from app.models.catalog import PetType
from app.schemas.catalog import (
    BulkActive,
    BulkResult,
    ProductCreate,
    ProductListItem,
    ProductRead,
    ProductSort,
    ProductUpdate,
    VariantCreate,
    VariantRead,
    VariantUpdate,
)
from app.schemas.common import Page, PageParams
from app.schemas.content import ProductImagesUpdate
from app.services import catalog

router = admin_router("/products", "admin-products")

CanList = Annotated[User, Depends(require_permission("products", "list"))]
CanView = Annotated[User, Depends(require_permission("products", "view"))]
CanCreate = Annotated[User, Depends(require_permission("products", "create"))]
CanUpdate = Annotated[User, Depends(require_permission("products", "update"))]
CanDelete = Annotated[User, Depends(require_permission("products", "delete"))]
StorageDep = Annotated[ObjectStorage, Depends(get_storage)]


class ProductFilters(PageParams):
    q: str | None = None
    category_id: uuid.UUID | None = None
    pet_type: PetType | None = None
    brand: str | None = None
    is_active: bool | None = None
    low_stock: bool | None = None
    sort: ProductSort = "newest"


def filters_of(q: ProductFilters) -> dict[str, object]:
    return q.model_dump(exclude={"page", "page_size"})


@router.get(
    "",
    response_model=Page[ProductListItem],
    status_code=200,
    summary="Search products",
    name="list",
)
async def list_products(
    session: SessionDep, _: CanList, q: Annotated[ProductFilters, Query()]
) -> Page[ProductListItem]:
    items, total = await catalog.list_products(session, q, **filters_of(q))  # type: ignore[arg-type]
    return Page(items=items, total=total, page=q.page, page_size=q.page_size)


@router.post(
    "", response_model=ProductRead, status_code=201, summary="Create a product with variants"
)
async def create(
    session: SessionDep, user: CanCreate, audit: AuditDep, body: ProductCreate
) -> ProductRead:
    p = await catalog.create_product(session, body, user.id)
    read = await catalog.product_read(session, p)
    audit.record("product", p.id, after=await catalog.snapshot(session, p))
    return read


@router.post(
    "/bulk-active",
    response_model=BulkResult,
    status_code=200,
    summary="Activate or deactivate many",
    name="bulk_active",
)
async def bulk_active(
    session: SessionDep, _: CanUpdate, audit: AuditDep, body: BulkActive
) -> BulkResult:
    n = await catalog.bulk_set_active(session, body.ids, body.is_active)
    audit.record(
        "product", None, ids=[str(i) for i in body.ids], is_active=body.is_active, updated=n
    )
    return BulkResult(updated=n)


@router.get("/{product_id}", response_model=ProductRead, status_code=200, summary="One product")
async def get(
    session: SessionDep, _: CanView, audit: AuditDep, storage: StorageDep, product_id: uuid.UUID
) -> ProductRead:
    p = await catalog.get_product(session, product_id)
    audit.record("product", p.id)
    return await catalog.product_read(session, p, storage)


@router.put(
    "/{product_id}/images",
    response_model=ProductRead,
    status_code=200,
    summary="Set the ordered images (first = cover, max 8)",
    name="set_images",
)
async def set_images(
    session: SessionDep,
    _: CanUpdate,
    audit: AuditDep,
    storage: StorageDep,
    product_id: uuid.UUID,
    body: ProductImagesUpdate,
) -> ProductRead:
    p = await catalog.get_product(session, product_id)
    before = [str(i.media_id) for i in await catalog.product_images(session, p.id, None)]
    await catalog.set_images(session, p, body.images)
    audit.record(
        "product",
        p.id,
        before={"images": before},
        after={"images": [str(i.media_id) for i in body.images]},
    )
    return await catalog.product_read(session, p, storage)


@router.patch(
    "/{product_id}", response_model=ProductRead, status_code=200, summary="Update a product"
)
async def update(
    session: SessionDep, _: CanUpdate, audit: AuditDep, product_id: uuid.UUID, body: ProductUpdate
) -> ProductRead:
    p = await catalog.get_product(session, product_id)
    before = await catalog.snapshot(session, p)
    await catalog.update_product(session, p, body)
    audit.record("product", p.id, before=before, after=await catalog.snapshot(session, p))
    return await catalog.product_read(session, p)


@router.delete("/{product_id}", status_code=204, summary="Delete a product (soft)")
async def delete(
    session: SessionDep, _: CanDelete, audit: AuditDep, product_id: uuid.UUID
) -> Response:
    p = await catalog.get_product(session, product_id)
    audit.record("product", p.id, before={"name": p.name, "slug": p.slug})
    await catalog.delete_product(session, p)
    return Response(status_code=204)


@router.post(
    "/{product_id}/duplicate",
    response_model=ProductRead,
    status_code=201,
    summary="Copy as a draft",
)
async def duplicate(
    session: SessionDep, _: CanCreate, audit: AuditDep, product_id: uuid.UUID
) -> ProductRead:
    p = await catalog.get_product(session, product_id)
    copy = await catalog.duplicate_product(session, p)
    audit.record("product", copy.id, duplicated_from=str(p.id))
    return await catalog.product_read(session, copy)


# ---------------------------------------------------------------- variants


@router.post(
    "/{product_id}/variants",
    response_model=VariantRead,
    status_code=201,
    summary="Add a variant",
    name="create_variant",
)
async def create_variant(
    session: SessionDep,
    user: CanUpdate,
    audit: AuditDep,
    product_id: uuid.UUID,
    body: VariantCreate,
) -> VariantRead:
    p = await catalog.get_product(session, product_id)
    v = await catalog.add_variant(session, p, body, user.id)
    audit.record("variant", v.id, after=body.model_dump(mode="json"), product_id=str(p.id))
    return catalog.variant_read(v)


@router.patch(
    "/variants/{variant_id}",
    response_model=VariantRead,
    status_code=200,
    summary="Update a variant",
    name="update_variant",
)
async def update_variant(
    session: SessionDep, _: CanUpdate, audit: AuditDep, variant_id: uuid.UUID, body: VariantUpdate
) -> VariantRead:
    v = await catalog.get_variant(session, variant_id)
    fields = set(VariantUpdate.model_fields) - {"clear_compare_at_price", "clear_image"}
    before = {k: getattr(v, k) for k in fields}
    await catalog.update_variant(session, v, body)
    audit.record("variant", v.id, before=before, after={k: getattr(v, k) for k in fields})
    return catalog.variant_read(v)


@router.delete(
    "/variants/{variant_id}",
    status_code=204,
    summary="Delete a variant (soft)",
    name="delete_variant",
)
async def delete_variant(
    session: SessionDep, _: CanUpdate, audit: AuditDep, variant_id: uuid.UUID
) -> Response:
    v = await catalog.get_variant(session, variant_id)
    audit.record("variant", v.id, before={"sku": v.sku, "name": v.name})
    await catalog.delete_variant(session, v)
    return Response(status_code=204)
