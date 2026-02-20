import pytest

from app.infra.messaging.redis_streams import RedisStreamsConsumer
from app.presentation import run_worker


def test_unknown_messaging_provider_fails_fast(monkeypatch):
    monkeypatch.setattr(run_worker.settings, "messaging_provider", "unknown")

    with pytest.raises(RuntimeError, match="Unsupported messaging provider"):
        run_worker.create_consumer_from_config()


def test_pubsub_provider_not_implemented(monkeypatch):
    monkeypatch.setattr(run_worker.settings, "messaging_provider", "pubsub")

    with pytest.raises(
        RuntimeError,
        match="Pub/Sub provider not implemented in this delivery",
    ):
        run_worker.create_consumer_from_config()


def test_redis_provider_uses_redis_consumer_path(monkeypatch):
    class FakeRedisAsyncio:
        @staticmethod
        def from_url(url, decode_responses):
            assert url == "redis://test:6379/0"
            assert decode_responses is True
            return object()

    monkeypatch.setattr(run_worker.settings, "messaging_provider", "redis")
    monkeypatch.setattr(run_worker.settings, "redis_url", "redis://test:6379/0")
    monkeypatch.setattr(run_worker.settings, "max_processing_attempts", 9)
    monkeypatch.setattr(run_worker.settings, "ingestion_dlq_topic", "dlq-test")
    monkeypatch.setattr(run_worker, "_check_redis_available", lambda: True)
    monkeypatch.setattr(
        run_worker.importlib,
        "import_module",
        lambda module_name: FakeRedisAsyncio if module_name == "redis.asyncio" else None,
    )

    consumer = run_worker.create_consumer_from_config()

    assert isinstance(consumer, RedisStreamsConsumer)
    assert consumer._max_attempts == 9
    assert consumer._dlq_topic == "dlq-test"
