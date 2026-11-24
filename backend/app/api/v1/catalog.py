"""Public catalog for the storefront (P2-P5, P19, R5, R22). Anyone can read.

The one write is the anonymous search log (R26, A22): term and result count only.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field

from app.core.db import SessionDep
from app.integrations.storage import ObjectStorage, get_storage
from app.schemas.common import Page, PageParams
from app.schemas.shop import ShopCategory, ShopFacets, ShopFilters, ShopProduct, ShopProductCard
from app.schemas.wishlist import ProductIds
from app.services import search_log
from app.services import shop as shop_service

router = APIRouter(prefix="/catalog", tags=["catalog"])

StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
CACHE = "public, max-age=0, s-maxage=60, stale-while-revalidate=300"


@router.get(
    "/products",
    response_model=Page[ShopProductCard],
    status_code=200,
    summary="Browse and search products",
    name="list_products",
)
async def list_products(
    session: SessionDep,
    storage: StorageDep,
    response: Response,
    page: Annotated[PageParams, Query()],
    filters: Annotated[ShopFilters, Query()],
) -> Page[ShopProductCard]:
    response.headers["Cache-Control"] = CACHE
    items, total = await shop_service.list_products(session, storage, page, filters)
    return Page(items=items, total=total, page=page.page, page_size=page.page_size)


class SearchLogIn(BaseModel):
    term: str = Field(max_length=200)


@router.post(
    "/search-log",
    status_code=204,
    summary="Log a submitted storefront search (term and result count only, R26)",
    name="log_search",
)
async def log_search(
    body: SearchLogIn, request: Request, session: SessionDep, storage: StorageDep
) -> Response:
    await search_log.record(
        session, storage, body.term, request.client.host if request.client else None
    )
    return Response(status_code=204)


@router.post(
    "/products/by-ids",
    response_model=list[ShopProductCard],
    status_code=200,
    summary="Cards for a list of product ids (wishlist page)",
    name="list_products_by_ids",
)
async def list_products_by_ids(
    body: ProductIds, session: SessionDep, storage: StorageDep
) -> list[ShopProductCard]:
    return await shop_service.cards_by_ids(session, storage, body.ids)


@router.get(
    "/products/{slug}",
    response_model=ShopProduct,
    status_code=200,
    summary="One product with its variants",
    name="get_product",
)
async def get_product(
    session: SessionDep, storage: StorageDep, response: Response, slug: str
) -> ShopProduct:
    response.headers["Cache-Control"] = CACHE
    return await shop_service.get_product(session, storage, slug)


@router.get(
    "/products/{slug}/related",
    response_model=list[ShopProductCard],
    status_code=200,
    summary="Related products",
    name="list_related",
)
async def list_related(
    session: SessionDep, storage: StorageDep, response: Response, slug: str
) -> list[ShopProductCard]:
    response.headers["Cache-Control"] = CACHE
    return await shop_service.related(session, storage, slug)


@router.get(
    "/categories",
    response_model=list[ShopCategory],
    status_code=200,
    summary="Active categories with product counts",
    name="list_categories",
)
async def list_categories(session: SessionDep, response: Response) -> list[ShopCategory]:
    response.headers["Cache-Control"] = CACHE
    return await shop_service.list_categories(session)


@router.get(
    "/facets",
    response_model=ShopFacets,
    status_code=200,
    summary="Filter options for the shop sidebar",
    name="get_facets",
)
async def get_facets(
    session: SessionDep, response: Response, pet_type: str | None = None
) -> ShopFacets:
    response.headers["Cache-Control"] = CACHE
    return await shop_service.facets(session, pet_type if pet_type in ("dog", "cat") else None)
