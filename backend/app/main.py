from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import system
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.openapi import operation_id

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=system.API_VERSION,
        generate_unique_id_function=operation_id,
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(system.router, prefix=API_PREFIX)
    return app


app = create_app()
