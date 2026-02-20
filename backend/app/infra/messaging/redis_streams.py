"""
Redis Streams adapter for messaging infrastructure.

Implements MessagePublisher and MessageConsumer interfaces using Redis Streams.
Handles optional redis dependency defensively.
"""

from __future__ import annotations

import json
from typing import Callable, Awaitable, Any
from datetime import datetime
from decimal import Decimal
from uuid import UUID

import structlog

from app.infra.messaging.base import MessagePublisher, MessageConsumer
from app.application.message_contracts import IngestionMessageV1
from app.infra.config import settings

logger = structlog.get_logger()

try:
    import redis.asyncio as aioredis
    redis_available = True
except ImportError:
    aioredis = None  # type: ignore
    redis_available = False


def _serialize_message(message: IngestionMessageV1) -> str:
    """
    Serialize IngestionMessageV1 to JSON string.
    
    Handles Pydantic v2 serialization which properly converts
    UUID, datetime, and Decimal types.
    """
    return message.model_dump_json()


def _deserialize_message(data: dict[str, Any]) -> IngestionMessageV1:
    """
    Deserialize JSON data to IngestionMessageV1.
    
    Uses Pydantic's model_validate to handle type coercion.
    """
    return IngestionMessageV1.model_validate(data)


class RedisStreamsPublisher(MessagePublisher):
    """
    Redis Streams implementation of MessagePublisher.
    
    Publishes messages to Redis Streams using XADD command.
    """

    def __init__(self, redis_client: Any | None = None) -> None:
        """
        Initialize the publisher.
        
        Args:
            redis_client: An optional aioredis.Redis client instance.
                         If not provided, must be set before publishing.
        """
        if not redis_available:
            raise RuntimeError(
                "Redis support requires 'redis' package. "
                "Install with: pip install redis"
            )
        self._redis = redis_client
        self._logger = logger.bind(adapter="RedisStreamsPublisher")

    def set_client(self, redis_client: Any) -> None:
        """Set the Redis client instance."""
        self._redis = redis_client

    async def publish(self, topic: str, message: IngestionMessageV1) -> None:
        """
        Publish a message to a Redis Stream.
        
        Args:
            topic: The stream name (Redis key).
            message: The IngestionMessageV1 payload to publish.
            
        Raises:
            RuntimeError: If Redis client is not set.
            Exception: If publishing fails (connection issues, etc.).
        """
        if self._redis is None:
            raise RuntimeError("Redis client not set. Call set_client() first.")

        try:
            payload = _serialize_message(message)
            xadd_kwargs: dict[str, Any] = {}
            if settings.ingestion_stream_maxlen > 0:
                xadd_kwargs["maxlen"] = settings.ingestion_stream_maxlen
                xadd_kwargs["approximate"] = settings.stream_trim_approximate
            await self._redis.xadd(topic, {"data": payload}, **xadd_kwargs)
            self._logger.debug(
                "message_published",
                topic=topic,
                message_id=str(message.message_id),
                ingestion_id=str(message.ingestion_id),
            )
        except Exception as e:
            self._logger.error(
                "publish_failed",
                topic=topic,
                error=str(e),
                message_id=str(message.message_id),
            )
            raise


class RedisStreamsConsumer(MessageConsumer):
    """
    Redis Streams implementation of MessageConsumer.
    
    Consumes messages from Redis Streams using XREADGROUP for consumer group support.
    """

    def __init__(
        self,
        redis_client: Any | None = None,
        consumer_group: str = "smartprice-consumers",
        consumer_name: str | None = None,
    ) -> None:
        """
        Initialize the consumer.
        
        Args:
            redis_client: An optional aioredis.Redis client instance.
            consumer_group: The Redis consumer group name.
            consumer_name: Unique consumer identifier (defaults to uuid4).
        """
        if not redis_available:
            raise RuntimeError(
                "Redis support requires 'redis' package. "
                "Install with: pip install redis"
            )
        
        self._redis = redis_client
        self._consumer_group = consumer_group
        self._consumer_name = consumer_name or str(UUID(int=0))  # Default until started
        self._max_attempts = 5
        self._dlq_topic = "ingestion-events-dlq"
        self._stream_maxlen = settings.ingestion_stream_maxlen
        self._dlq_maxlen = settings.ingestion_dlq_maxlen
        self._trim_approximate = settings.stream_trim_approximate
        self._handlers: dict[str, Callable[[IngestionMessageV1], Awaitable[None]]] = {}
        self._running = False
        self._logger = logger.bind(adapter="RedisStreamsConsumer")

    async def _xadd_with_retention(
        self,
        topic: str,
        fields: dict[str, Any],
    ) -> None:
        if self._redis is None:
            raise RuntimeError("Redis client not set.")

        maxlen = self._dlq_maxlen if topic == self._dlq_topic else self._stream_maxlen
        xadd_kwargs: dict[str, Any] = {}
        if maxlen > 0:
            xadd_kwargs["maxlen"] = maxlen
            xadd_kwargs["approximate"] = self._trim_approximate

        await self._redis.xadd(topic, fields, **xadd_kwargs)

    def set_client(self, redis_client: Any) -> None:
        """Set the Redis client instance."""
        self._redis = redis_client

    async def _ensure_consumer_group(self, topic: str) -> None:
        """Create consumer group if it doesn't exist."""
        if self._redis is None:
            raise RuntimeError("Redis client not set.")
        
        try:
            await self._redis.xgroup_create(topic, self._consumer_group, id="0", mkstream=True)
            self._logger.debug("consumer_group_created", topic=topic, group=self._consumer_group)
        except Exception as e:
            # Group likely already exists
            self._logger.debug("consumer_group_create_skipped", topic=topic, reason=str(e))

    async def subscribe(
        self,
        topic: str,
        handler: Callable[[IngestionMessageV1], Awaitable[None]],
    ) -> None:
        """
        Subscribe to a Redis Stream topic.
        
        Args:
            topic: The stream name (Redis key).
            handler: Async function to process received messages.
            
        Raises:
            RuntimeError: If Redis client is not set.
        """
        if self._redis is None:
            raise RuntimeError("Redis client not set. Call set_client() first.")

        self._handlers[topic] = handler
        await self._ensure_consumer_group(topic)
        self._logger.info("subscribed_to_topic", topic=topic, handler=handler.__name__)

    async def start_consuming(self) -> None:
        """
        Start the consumption loop.
        
        This is a long-running method that continuously reads from subscribed streams.
        Should be run within an asyncio task.
        """
        if self._redis is None:
            raise RuntimeError("Redis client not set. Call set_client() first.")
        
        if not self._handlers:
            self._logger.warning("no_handlers_registered")
            return

        self._running = True
        streams = {topic: ">" for topic in self._handlers}
        
        self._logger.info(
            "starting_consumption_loop",
            topics=list(self._handlers.keys()),
            consumer_group=self._consumer_group,
            consumer=self._consumer_name,
        )

        while self._running:
            try:
                response = await self._redis.xreadgroup(
                    groupname=self._consumer_group,
                    consumername=self._consumer_name,
                    streams=streams,
                    count=1,
                    block=5000,
                )

                if not response:
                    continue

                for stream_data in response:
                    stream_name = stream_data[0]
                    messages = stream_data[1]
                    
                    for msg_id, fields in messages:
                        await self._process_message(stream_name, msg_id, fields)

            except Exception as e:
                self._logger.error("consumption_error", error=str(e))
                await self._async_sleep(1)

    async def _process_message(
        self,
        stream_name: str,
        msg_id: str,
        fields: dict[str, Any],
    ) -> None:
        """Process a single message from the stream."""
        handler = self._handlers.get(stream_name)
        if not handler:
            self._logger.warning("no_handler_for_stream", stream=stream_name, msg_id=msg_id)
            return

        try:
            payload = fields.get("data", "{}")
            if isinstance(payload, bytes):
                payload = payload.decode("utf-8")
            
            data = json.loads(payload)
            message = _deserialize_message(data)
            
            self._logger.debug(
                "processing_message",
                stream=stream_name,
                msg_id=msg_id,
                message_id=str(message.message_id),
            )

            await handler(message)
            if self._redis is None:
                raise RuntimeError("Redis client not set.")
            await self._redis.xack(stream_name, self._consumer_group, msg_id)
            
            self._logger.debug("message_processed", stream=stream_name, msg_id=msg_id)

        except json.JSONDecodeError as e:
            self._logger.error("json_decode_failed", stream=stream_name, msg_id=msg_id, error=str(e))
            if self._redis is None:
                return

            try:
                await self._redis.xack(stream_name, self._consumer_group, msg_id)
                self._logger.warning("malformed_message_acked", stream=stream_name, msg_id=msg_id)
            except Exception as ack_error:
                self._logger.error(
                    "malformed_message_ack_failed",
                    stream=stream_name,
                    msg_id=msg_id,
                    error=str(ack_error),
                )
        except Exception as e:
            self._logger.error("message_processing_failed", stream=stream_name, msg_id=msg_id, error=str(e))
            
            if self._redis is None:
                return

            try:
                payload = fields.get("data", "{}")
                attempt = int(fields.get("attempt_count", 0)) + 1
                
                if attempt >= self._max_attempts:
                    self._logger.warning("routing_to_dlq", stream=stream_name, msg_id=msg_id, attempt=attempt)
                    await self._xadd_with_retention(
                        self._dlq_topic,
                        {"data": payload, "error": str(e), "attempt_count": str(attempt)},
                    )
                else:
                    self._logger.info("requeueing_message", stream=stream_name, msg_id=msg_id, attempt=attempt)
                    await self._xadd_with_retention(
                        stream_name,
                        {"data": payload, "attempt_count": str(attempt)},
                    )
                
                await self._redis.xack(stream_name, self._consumer_group, msg_id)
            except Exception as re:
                self._logger.error("retry_logic_failed", stream=stream_name, msg_id=msg_id, error=str(re))

    async def stop_consuming(self) -> None:
        """
        Stop the consumption loop gracefully.
        
        Sets the running flag to False, causing the loop to exit
        after the current iteration completes.
        """
        self._running = False
        self._logger.info("stop_requested", consumer=self._consumer_name)

    @staticmethod
    async def _async_sleep(seconds: float) -> None:
        """Async sleep helper for testing purposes."""
        import asyncio
        await asyncio.sleep(seconds)
