"""Public store branding for the storefront (A17, R22, D31)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status

from app.core.db import SessionDep
from app.integrations.storage import ObjectStorage, get_storage
from app.schemas.brand import BrandData, BrandPublicRead
from app.services import brand as brand_service

router = APIRouter(tags=["brand"])

# Shared caches may hold it for a minute; browsers revalidate with the ETag (D29).
CACHE_CONTROL = "public, max-age=0, s-maxage=60, stale-while-revalidate=300"


@router.get(
    "/brand",
    response_model=BrandPublicRead,
    status_code=status.HTTP_200_OK,
    summary="The published store brand",
    responses={304: {"description": "Not modified (ETag matched)"}},
)
async def get(
    session: SessionDep,
    response: Response,
    storage: Annotated[ObjectStorage, Depends(get_storage)],
    if_none_match: str | None = Header(default=None),
) -> BrandPublicRead | Response:
    version = await brand_service.get_published(session)
    etag = f'"{version.id}"'
    headers = {"ETag": etag, "Cache-Control": CACHE_CONTROL}
    if if_none_match == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    response.headers.update(headers)
    data = BrandData.model_validate(version.data)
    logo, logo_inverse = await brand_service.logos(session, storage, data)
    return BrandPublicRead(version=version.id, data=data, logo=logo, logo_inverse=logo_inverse)
