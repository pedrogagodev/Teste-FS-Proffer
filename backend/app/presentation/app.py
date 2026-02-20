"""
FastAPI application factory.

Creates and configures the app: registers routers, CORS, exception handlers, and logging.
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.application.product_service import ProductAlreadyExistsError
from app.application.suggestion_service import (
    SuggestionNotFoundError,
    SuggestionNotPendingError,
)
from app.infra.config import settings
from app.infra.logging import setup_logging
from app.presentation.middleware import RequestIdMiddleware
from app.presentation.rate_limiter import RateLimitMiddleware
from app.presentation.routes import health, ingest, products, suggestions
from app.workers import health as worker_health

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    from app.infra.database import engine
    from app.presentation.dependencies import set_message_publisher
    redis_client = None

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("Database connection verified on startup")
    except Exception:
        logger.exception("Database connection failed on startup")
        raise

    if settings.messaging_provider == "redis":
        import redis.asyncio as aioredis
        from app.infra.messaging.redis_streams import RedisStreamsPublisher

        redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
        publisher = RedisStreamsPublisher(redis_client=redis_client)
        set_message_publisher(publisher)
        logger.info("Redis publisher configured on startup")

    yield

    set_message_publisher(None)
    if redis_client is not None:
        await redis_client.aclose()
    await engine.dispose()
    logger.info("Database connections closed and publisher cleared on shutdown")


def create_app() -> FastAPI:
    setup_logging(
        json_output=settings.app_env == "production",
        log_level=settings.log_level,
    )

    if "*" in settings.cors_origins and settings.app_env == "production":
        logger.warning("CORS is configured to allow all origins (*) in production")

    app = FastAPI(
        title="SmartPrice Engine",
        description=(
            "Motor de precificação inteligente da PharmaFlow. "
            "Ingere preços de concorrentes e sugere atualizações de preço "
            "baseadas em regras de negócio de margem e competitividade."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(RateLimitMiddleware, requests_per_minute=60, burst_size=20)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(RequestIdMiddleware)


    @app.exception_handler(SuggestionNotFoundError)
    async def suggestion_not_found_handler(
        request: Request, exc: SuggestionNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": str(exc)},
        )

    @app.exception_handler(SuggestionNotPendingError)
    async def suggestion_not_pending_handler(
        request: Request, exc: SuggestionNotPendingError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": str(exc)},
        )

    @app.exception_handler(ProductAlreadyExistsError)
    async def product_already_exists_handler(
        request: Request, exc: ProductAlreadyExistsError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    app.include_router(health.router)
    app.include_router(ingest.router)
    app.include_router(suggestions.router)
    app.include_router(products.router)
    app.include_router(worker_health.router)

    return app
