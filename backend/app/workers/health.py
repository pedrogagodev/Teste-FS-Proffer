import logging

import redis.asyncio as aioredis
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.infra.config import settings
from app.presentation.schemas.health import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Worker Health"])
MAX_CONSUMER_IDLE_MS = 30000


@router.get(
    "/health/worker",
    response_model=HealthResponse,
    summary="Worker health check",
    responses={503: {"model": HealthResponse, "description": "Worker degraded"}},
)
async def worker_health_check() -> JSONResponse:
    if settings.messaging_provider != "redis":
        return JSONResponse(
            status_code=503,
            content=HealthResponse(
                status="degraded",
                service="smartprice-worker",
                database="unsupported_messaging_provider",
            ).model_dump(),
        )

    redis_client = aioredis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )

    try:
        _ = await redis_client.ping()
        consumers = await redis_client.xinfo_consumers(
            settings.ingestion_topic,
            settings.ingestion_consumer_group,
        )

        if not consumers:
            return JSONResponse(
                status_code=503,
                content=HealthResponse(
                    status="degraded",
                    service="smartprice-worker",
                    database="no_active_consumer",
                ).model_dump(),
            )

        idle_values = []
        for consumer in consumers:
            idle_raw = consumer.get("idle", MAX_CONSUMER_IDLE_MS + 1)
            try:
                idle_values.append(int(idle_raw))
            except (TypeError, ValueError):
                idle_values.append(MAX_CONSUMER_IDLE_MS + 1)

        min_idle_ms = min(idle_values)
        if min_idle_ms > MAX_CONSUMER_IDLE_MS:
            return JSONResponse(
                status_code=503,
                content=HealthResponse(
                    status="degraded",
                    service="smartprice-worker",
                    database=f"stale_consumer_idle_ms={min_idle_ms}",
                ).model_dump(),
            )

        return JSONResponse(
            status_code=200,
            content=HealthResponse(
                status="ok",
                service="smartprice-worker",
                database=f"consumer_idle_ms={min_idle_ms}",
            ).model_dump(),
        )
    except Exception as exc:
        logger.error("Worker health check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content=HealthResponse(
                status="degraded",
                service="smartprice-worker",
                database=f"error: {exc}",
            ).model_dump(),
        )
    finally:
        await redis_client.aclose()
