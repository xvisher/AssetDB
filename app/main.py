from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.v1 import webhooks
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import AssetDBError, assetdb_exception_handler
from app.core.logging import configure_logging, logger

# Import all connectors to register them
import app.connectors.abm  # noqa: F401
import app.connectors.jira  # noqa: F401
import app.connectors.mdm  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging(settings.LOG_LEVEL)
    logger.info("AssetDB starting", env=settings.APP_ENV)
    yield
    logger.info("AssetDB shutting down")


def create_app() -> FastAPI:
    app = FastAPI(
        title="AssetDB",
        description="SaaS Asset Tracking Platform",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.APP_ENV == "development" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers
    app.add_exception_handler(AssetDBError, assetdb_exception_handler)  # type: ignore[arg-type]

    # Prometheus metrics
    Instrumentator().instrument(app).expose(app, endpoint="/metrics")

    # API routes
    app.include_router(api_router, prefix="/api/v1")

    # Stripe webhooks live outside /api/v1 — no auth middleware, raw body needed
    app.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])

    # Health check
    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok", "version": "0.1.0", "env": settings.APP_ENV}

    return app


app = create_app()
