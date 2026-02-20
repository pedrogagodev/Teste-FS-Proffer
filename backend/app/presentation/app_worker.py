from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.application.ingestion_service import IngestionService
from app.application.ingestion_processing_service import IngestionProcessingService
from app.infra.config import settings
from app.infra.database import async_session_factory
from app.infra.repositories import (
    CompetitorPriceRepository,
    PriceSuggestionRepository,
    ProductRepository,
)
from app.workers.price_ingestion_worker import PriceIngestionWorker

if TYPE_CHECKING:
    from app.infra.messaging.base import MessageConsumer
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class WorkerDependencies:

    def __init__(self, consumer: MessageConsumer | None = None) -> None:
        self.consumer: MessageConsumer | None = consumer
        self._session: AsyncSession | None = None
        self._product_repo: ProductRepository | None = None
        self._competitor_price_repo: CompetitorPriceRepository | None = None
        self._suggestion_repo: PriceSuggestionRepository | None = None
        self._ingestion_service: IngestionService | None = None
        self._processing_service: IngestionProcessingService | None = None
        self._worker: PriceIngestionWorker | None = None

    async def initialize(self) -> None:
        logger.info("Initializing worker dependencies...")

        self._session = async_session_factory()
        session = self._session
        assert session is not None

        self._product_repo = ProductRepository(self._session)
        self._competitor_price_repo = CompetitorPriceRepository(self._session)
        self._suggestion_repo = PriceSuggestionRepository(self._session)

        self._ingestion_service = IngestionService(
            product_repo=self._product_repo,
            competitor_price_repo=self._competitor_price_repo,
            suggestion_repo=self._suggestion_repo,
        )

        self._processing_service = IngestionProcessingService(
            ingestion_service=self._ingestion_service,
            on_success=session.commit,
            on_failure=session.rollback,
        )

        if self.consumer is None:
            raise RuntimeError(
                "MessageConsumer not provided. Pass a consumer instance when creating WorkerDependencies."
            )

        self._worker = PriceIngestionWorker(
            consumer=self.consumer,
            processing_service=self._processing_service,
            topic=settings.ingestion_topic,
        )

        logger.info("Worker dependencies initialized successfully")

    async def shutdown(self) -> None:
        logger.info("Shutting down worker dependencies...")

        if self._session:
            await self._session.close()
            logger.debug("Database session closed")

        logger.info("Worker dependencies shut down successfully")

    @property
    def worker(self) -> PriceIngestionWorker:
        if self._worker is None:
            raise RuntimeError("Worker not initialized. Call initialize() first.")
        return self._worker


def create_worker(consumer: MessageConsumer | None = None) -> "WorkerHandle":
    if consumer is None:
        raise RuntimeError(
            "MessageConsumer must be provided. Example: create_worker(consumer=RedisStreamsConsumer(redis_client))"
        )

    logger.info(
        "Creating PriceIngestionWorker: consumer_type=%s",
        consumer.__class__.__name__,
    )

    deps = WorkerDependencies(consumer=consumer)

    return WorkerHandle(worker_deps=deps)


class WorkerHandle:

    def __init__(self, worker_deps: WorkerDependencies) -> None:
        self._deps: WorkerDependencies = worker_deps
        self._initialized: bool = False

    async def start(self) -> None:
        if not self._initialized:
            await self._deps.initialize()
            self._initialized = True

        self._deps.worker.setup_signal_handlers()

        try:
            await self._deps.worker.start()
        finally:
            await self._deps.shutdown()

    def shutdown(self) -> None:
        self._deps.worker.shutdown()

    def setup_signal_handlers(self) -> None:
        self._deps.worker.setup_signal_handlers()


async def run_worker(consumer: MessageConsumer | None = None) -> None:
    worker = create_worker(consumer=consumer)
    await worker.start()
