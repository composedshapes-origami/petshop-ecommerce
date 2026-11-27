import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    account,
    addresses,
    auth,
    brand,
    cart,
    catalog,
    checkout,
    content,
    jobs,
    marketplace,
    menus,
    payments,
    push,
    shipping,
    system,
    wishlist,
)
from app.api.v1.admin import activity as admin_activity
from app.api.v1.admin import branding as admin_branding
from app.api.v1.admin import categories as admin_categories
from app.api.v1.admin import content as admin_content
from app.api.v1.admin import customers as admin_customers
from app.api.v1.admin import exports as admin_exports
from app.api.v1.admin import inventory as admin_inventory
from app.api.v1.admin import marketplace as admin_marketplace
from app.api.v1.admin import marketplace_pricing as admin_marketplace_pricing
from app.api.v1.admin import media as admin_media
from app.api.v1.admin import menus as admin_menus
from app.api.v1.admin import notifications as admin_notifications
from app.api.v1.admin import orders as admin_orders
from app.api.v1.admin import payments as admin_payments
from app.api.v1.admin import products as admin_products
from app.api.v1.admin import push_broadcasts as admin_push_broadcasts
from app.api.v1.admin import reports as admin_reports
from app.api.v1.admin import retention as admin_retention
from app.api.v1.admin import roles as admin_roles
from app.api.v1.admin import users as admin_users
from app.api.v1.admin import vouchers as admin_vouchers
from app.core.bootstrap import ensure_superadmin
from app.core.config import get_settings
from app.core.db import SessionFactory
from app.core.errors import install_error_handlers
from app.core.headers import SecurityHeadersMiddleware
from app.core.limits import BodyLimitMiddleware, RateLimitMiddleware
from app.core.openapi import operation_id
from app.core.origin import OriginCheckMiddleware
from app.core.proxy import ProxyMiddleware
from app.integrations.storage import MediaFiles, media_root

API_PREFIX = "/api/v1"

# Server-to-server calls can't send our Origin; they authenticate another way (D30).
ORIGIN_EXEMPT_PATHS: tuple[str, ...] = (
    f"/api/v1/shipping{shipping.KIRIMINAJA_WEBHOOK}",  # Bearer API key (D10)
    f"/api/v1{payments.MIDTRANS_NOTIFICATION}",  # signature_key + Status API (D8)
    f"/api/v1{payments.EXPIRE_JOB}",  # Bearer JOBS_SECRET (D9)
    f"/api/v1{jobs.RETENTION_JOB}",  # Bearer JOBS_SECRET (R25)
    f"/api/v1{jobs.MARKETPLACE_SYNC_JOB}",  # Bearer JOBS_SECRET (R24)
    f"/api/v1{jobs.PUSH_ALERTS_JOB}",  # Bearer JOBS_SECRET (R27)
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    logging.basicConfig(level=logging.INFO)
    async with SessionFactory() as session:
        await ensure_superadmin(session, get_settings())  # D22
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=system.API_VERSION,
        generate_unique_id_function=operation_id,
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    # Starlette runs the last-added middleware first. Outside in: the real client
    # IP and scheme, security headers on every answer, per-IP limits, body cap,
    # CORS for preflights, then the Origin check against cross-site writes (D30, D39).
    app.add_middleware(
        OriginCheckMiddleware,
        allowed_origins=settings.cors_origins,
        exempt_paths=ORIGIN_EXEMPT_PATHS,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,  # exact list, validated in Settings
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        max_age=600,
    )
    app.add_middleware(BodyLimitMiddleware, settings=settings)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(ProxyMiddleware, settings=settings)
    install_error_handlers(app)
    if settings.storage_backend == "local":
        # Image hosting from disk (D18, D43). WebP files written by LocalStorage.
        app.mount("/media", MediaFiles(directory=media_root(settings.media_dir)), name="media")
    app.include_router(system.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(brand.router, prefix=API_PREFIX)
    app.include_router(menus.router, prefix=API_PREFIX)
    app.include_router(content.router, prefix=API_PREFIX)
    app.include_router(catalog.router, prefix=API_PREFIX)
    app.include_router(shipping.router, prefix=API_PREFIX)
    app.include_router(cart.router, prefix=API_PREFIX)
    app.include_router(account.router, prefix=API_PREFIX)
    app.include_router(wishlist.router, prefix=API_PREFIX)
    app.include_router(addresses.router, prefix=API_PREFIX)
    app.include_router(checkout.router, prefix=API_PREFIX)
    app.include_router(payments.router, prefix=API_PREFIX)
    app.include_router(jobs.router, prefix=API_PREFIX)
    app.include_router(marketplace.router, prefix=API_PREFIX)
    app.include_router(push.router, prefix=API_PREFIX)
    for admin in (
        admin_exports,  # first: …/export.xlsx must not reach a /{id} route
        admin_branding,
        admin_menus,
        admin_roles,
        admin_users,
        admin_activity,
        admin_retention,
        admin_categories,
        admin_products,
        admin_inventory,
        admin_vouchers,
        admin_orders,
        admin_payments,
        admin_customers,
        admin_reports,
        admin_marketplace_pricing,
        admin_marketplace,
        admin_media,
        admin_notifications,
        admin_push_broadcasts,
        admin_content,
    ):
        app.include_router(admin.router, prefix=API_PREFIX)
    return app


app = create_app()
