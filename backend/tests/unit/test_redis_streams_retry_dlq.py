import pytest
import json
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime, timezone
from app.infra.messaging.redis_streams import RedisStreamsConsumer
from app.application.message_contracts import IngestionMessageV1, MessageItemV1

@pytest.fixture
def fake_redis():
    redis = AsyncMock()
    return redis

@pytest.fixture
def consumer(fake_redis):
    c = RedisStreamsConsumer(
        redis_client=fake_redis,
        consumer_group="test-group",
        consumer_name="test-consumer"
    )
    # Mocking _async_sleep to speed up tests
    c._async_sleep = AsyncMock()
    return c

@pytest.fixture
def sample_message():
    return IngestionMessageV1(
        ingestion_id=uuid4(),
        batch_id="batch-123",
        received_at=datetime.now(timezone.utc),
        items=[MessageItemV1(sku="SKU1", competitor="COMP1", price=10.0)]
    )

@pytest.mark.asyncio
async def test_message_is_acked_on_success(fake_redis, consumer, sample_message):
    handler = AsyncMock()
    consumer._handlers["test-topic"] = handler
    
    payload = sample_message.model_dump_json()
    fields = {"data": payload}
    
    await consumer._process_message("test-topic", "123-0", fields)
    
    handler.assert_awaited_once_with(sample_message)
    fake_redis.xack.assert_awaited_once_with("test-topic", "test-group", "123-0")

@pytest.mark.asyncio
async def test_message_retries_on_failure(fake_redis, consumer, sample_message):
    handler = AsyncMock(side_effect=Exception("Processing failed"))
    consumer._handlers["test-topic"] = handler
    consumer._max_attempts = 3
    
    payload = sample_message.model_dump_json()
    fields = {"data": payload} # attempt_count missing, defaults to 0
    
    await consumer._process_message("test-topic", "123-0", fields)
    
    # Should increment attempt to 1, which is < 3, so re-queue
    fake_redis.xadd.assert_awaited_once()
    args, kwargs = fake_redis.xadd.call_args
    assert args[0] == "test-topic"
    assert args[1]["attempt_count"] == "1"
    assert args[1]["data"] == payload
    assert kwargs["maxlen"] == consumer._stream_maxlen
    assert kwargs["approximate"] is consumer._trim_approximate
    
    # Original message should be ACKed after re-queueing
    fake_redis.xack.assert_awaited_once_with("test-topic", "test-group", "123-0")

@pytest.mark.asyncio
async def test_message_goes_to_dlq_after_max_attempts(fake_redis, consumer, sample_message):
    handler = AsyncMock(side_effect=Exception("Processing failed"))
    consumer._handlers["test-topic"] = handler
    consumer._max_attempts = 3
    consumer._dlq_topic = "test-dlq"
    
    payload = sample_message.model_dump_json()
    # Simulate 2nd attempt (attempt_count=2)
    fields = {"data": payload, "attempt_count": "2"}
    
    await consumer._process_message("test-topic", "123-0", fields)
    
    # attempt = 2 + 1 = 3. 3 >= 3, so DLQ
    fake_redis.xadd.assert_awaited_once()
    args, kwargs = fake_redis.xadd.call_args
    assert args[0] == "test-dlq"
    assert args[1]["attempt_count"] == "3"
    assert args[1]["data"] == payload
    assert "error" in args[1]
    assert kwargs["maxlen"] == consumer._dlq_maxlen
    assert kwargs["approximate"] is consumer._trim_approximate
    
    # Original message should be ACKed after DLQ
    fake_redis.xack.assert_awaited_once_with("test-topic", "test-group", "123-0")
