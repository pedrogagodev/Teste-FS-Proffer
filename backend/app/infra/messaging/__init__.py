from app.infra.messaging.base import MessagePublisher, MessageConsumer

def _import_redis_streams():
    try:
        from app.infra.messaging.redis_streams import (
            RedisStreamsPublisher,
            RedisStreamsConsumer,
        )
        return RedisStreamsPublisher, RedisStreamsConsumer
    except ImportError:
        return None, None

def _import_pubsub():
    try:
        from app.infra.messaging.pubsub import (
            PubSubPublisher,
            PubSubConsumer,
        )
        return PubSubPublisher, PubSubConsumer
    except ImportError:
        return None, None


__all__ = [
    "MessagePublisher",
    "MessageConsumer",
    "RedisStreamsPublisher",
    "RedisStreamsConsumer",
    "PubSubPublisher",
    "PubSubConsumer",
]

_RedisStreamsPublisher, _RedisStreamsConsumer = _import_redis_streams()
_PubSubPublisher, _PubSubConsumer = _import_pubsub()

RedisStreamsPublisher = _RedisStreamsPublisher
RedisStreamsConsumer = _RedisStreamsConsumer
PubSubPublisher = _PubSubPublisher
PubSubConsumer = _PubSubConsumer
