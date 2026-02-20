from __future__ import annotations

import asyncio
import importlib
import logging
import sys
from typing import TYPE_CHECKING

from app.infra.logging import setup_logging
from app.infra.config import settings

if TYPE_CHECKING:
    from app.infra.messaging.base import MessageConsumer

logger = logging.getLogger(__name__)


def _check_redis_available() -> bool:
    try:
        _ = importlib.import_module("redis.asyncio")
        return True
    except ImportError:
        return False


def _check_pubsub_available() -> bool:
    try:
        _ = importlib.import_module("google.cloud.pubsub_v1")
        return True
    except ImportError:
        return False


def create_consumer_from_config() -> "MessageConsumer":
    provider = settings.messaging_provider.lower()

    if provider == "redis":
        if not _check_redis_available():
            raise RuntimeError("Redis provider requires 'redis' package")

        try:
            from app.infra.messaging.redis_streams import RedisStreamsConsumer

            aioredis = importlib.import_module("redis.asyncio")
            redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
            consumer = RedisStreamsConsumer(
                redis_client=redis_client,
                consumer_group=settings.ingestion_consumer_group,
            )
            consumer._max_attempts = settings.max_processing_attempts
            consumer._dlq_topic = settings.ingestion_dlq_topic
            consumer._stream_maxlen = settings.ingestion_stream_maxlen
            consumer._dlq_maxlen = settings.ingestion_dlq_maxlen
            consumer._trim_approximate = settings.stream_trim_approximate
            logger.info(
                "Created Redis Streams consumer "
                f"(max_attempts={consumer._max_attempts}, dlq={consumer._dlq_topic})"
            )
            return consumer
        except Exception as e:
            raise RuntimeError(f"Failed to create Redis consumer: {e}") from e

    if provider == "pubsub":
        raise RuntimeError("Pub/Sub provider not implemented in this delivery")

    raise RuntimeError("Unsupported messaging provider")


async def main() -> int:
    setup_logging(
        json_output=settings.app_env == "production",
        log_level=settings.log_level,
    )
    
    logger.info("Starting Price Ingestion Worker...")
    
    try:
        consumer = create_consumer_from_config()
        from app.presentation.app_worker import run_worker
        await run_worker(consumer=consumer)
        logger.info("Worker stopped gracefully")
        return 0
        
    except RuntimeError as e:
        logger.error(f"Configuration error: {e}")
        return 1
    except KeyboardInterrupt:
        logger.info("Worker interrupted by user")
        return 0
    except Exception as e:
        logger.exception(f"Worker failed with error: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
