from __future__ import annotations

import asyncio
import logging
import signal
from typing import TYPE_CHECKING

from app.application.message_contracts import IngestionMessageV1

if TYPE_CHECKING:
    from app.application.ingestion_processing_service import (
        IngestionProcessingService,
        ProcessingResult,
    )
    from app.infra.messaging.base import MessageConsumer

logger = logging.getLogger(__name__)


class PriceIngestionWorker:
    DEFAULT_TOPIC: str = "ingestion-events"

    def __init__(
        self,
        consumer: MessageConsumer,
        processing_service: IngestionProcessingService,
        topic: str | None = None,
    ) -> None:
        self._consumer: MessageConsumer = consumer
        self._processing_service: IngestionProcessingService = processing_service
        self._topic: str = topic or self.DEFAULT_TOPIC
        self._shutdown_event: asyncio.Event = asyncio.Event()
        self._running: bool = False

    async def start(self) -> None:
        logger.info(
            "Starting PriceIngestionWorker: topic=%s",
            self._topic,
        )

        self._running = True

        await self._consumer.subscribe(
            topic=self._topic,
            handler=self._handle_message,
        )

        consume_task = asyncio.create_task(
            self._consume_loop(),
            name="price_ingestion_consume_loop",
        )

        _ = await self._shutdown_event.wait()

        logger.info("Shutdown signal received, stopping consumer...")
        await self._consumer.stop_consuming()

        if not consume_task.done():
            _ = consume_task.cancel()
            try:
                _ = await consume_task
            except asyncio.CancelledError:
                pass

        self._running = False
        logger.info("PriceIngestionWorker stopped gracefully")

    async def _consume_loop(self) -> None:
        try:
            await self._consumer.start_consuming()
        except asyncio.CancelledError:
            logger.debug("Consume loop cancelled")
            raise
        except Exception:
            logger.exception("Consumer loop failed")
            self._shutdown_event.set()

    async def _handle_message(self, message: IngestionMessageV1) -> None:
        try:
            logger.debug(
                "Received message for processing: message_id=%s batch_id=%s item_count=%d",
                message.message_id,
                message.batch_id,
                len(message.items),
            )

            result: ProcessingResult = await self._processing_service.process_message(
                message
            )
        except Exception:
            logger.exception(
                "Unhandled exception processing message: message_id=%s",
                getattr(message, "message_id", "UNKNOWN"),
            )
            raise

        if result.success:
            logger.info(
                ("Message processed successfully: message_id=%s batch_id=%s "
                 "items_processed=%d items_inserted=%d suggestions_generated=%d"),
                result.message_id,
                result.batch_id,
                result.items_processed,
                result.items_inserted,
                result.suggestions_generated,
            )
            return

        error_msg = result.error_message or "Unknown processing error"
        logger.error(
            "Message processing failed: message_id=%s batch_id=%s error=%s",
            result.message_id,
            result.batch_id,
            error_msg,
        )
        raise MessageProcessingError(error_msg)

    def shutdown(self) -> None:
        if self._running:
            logger.info("Shutdown requested")
            self._shutdown_event.set()
        else:
            logger.warning("Shutdown requested but worker is not running")

    def setup_signal_handlers(self) -> None:
        try:
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(sig, self.shutdown)
            logger.debug("Signal handlers registered")
        except RuntimeError:
            logger.debug("No event loop running, skipping signal handler setup")


class MessageProcessingError(Exception):
    pass
