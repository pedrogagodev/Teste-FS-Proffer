from app.infra.config import Settings


def test_async_settings_defaults():
    s = Settings(
        database_url="postgresql+asyncpg://u:p@db:5432/x",
        database_url_sync="postgresql://u:p@db:5432/x",
        api_keys=["k1"],
    )
    assert s.messaging_provider == "redis"
    assert s.async_strict_mode is True
    assert s.ingestion_topic == "ingestion-events"
    assert s.ingestion_consumer_group == "smartprice-consumers"
    assert s.ingestion_dlq_topic == "ingestion-events-dlq"
    assert s.max_processing_attempts == 5
    assert s.ingestion_stream_maxlen == 500000
    assert s.ingestion_dlq_maxlen == 100000
    assert s.stream_trim_approximate is True
