from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    database_url_sync: str
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle: int = 3600

    emergency_sync_mode: bool = False
    emergency_sync_mode_max_items: int = 100
    api_keys: list[str]

    messaging_provider: str = "redis"
    redis_url: str = "redis://redis:6379/0"
    async_strict_mode: bool = True
    ingestion_topic: str = "ingestion-events"
    ingestion_consumer_group: str = "smartprice-consumers"
    ingestion_dlq_topic: str = "ingestion-events-dlq"
    max_processing_attempts: int = 5
    ingestion_stream_maxlen: int = 500000
    ingestion_dlq_maxlen: int = 100000
    stream_trim_approximate: bool = True

    @property
    def db_echo(self) -> bool:
        return self.app_env == "development"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
