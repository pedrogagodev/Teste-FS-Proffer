from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Awaitable, Callable

from app.application.dtos import IngestItemDTO
from app.application.message_contracts import IngestionMessageV1

if TYPE_CHECKING:
    from app.application.ingestion_service import IngestionService
    from app.application.dtos import IngestResultDTO

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProcessingResult:
    success: bool
    message_id: str
    batch_id: str
    items_processed: int
    items_inserted: int
    suggestions_generated: int
    skus_not_found: list[str]
    error_message: str | None = None


class IngestionProcessingService:

    def __init__(
        self,
        ingestion_service: IngestionService,
        on_success: Callable[[], Awaitable[None]] | None = None,
        on_failure: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._ingestion_service: IngestionService = ingestion_service
        self._on_success = on_success
        self._on_failure = on_failure

    async def process_message(self, message: IngestionMessageV1) -> ProcessingResult:
        logger.info(
            "Processing ingestion message: message_id=%s batch_id=%s item_count=%d ingestion_id=%s",
            message.message_id,
            message.batch_id,
            len(message.items),
            message.ingestion_id,
        )

        try:
            ingest_items = self._transform_items(message)

            if not ingest_items:
                logger.warning(
                    "No valid items to process after transformation: message_id=%s",
                    message.message_id,
                )
                return ProcessingResult(
                    success=True,
                    message_id=str(message.message_id),
                    batch_id=message.batch_id,
                    items_processed=0,
                    items_inserted=0,
                    suggestions_generated=0,
                    skus_not_found=[],
                )

            result: IngestResultDTO = await self._ingestion_service.ingest(ingest_items)

            if self._on_success is not None:
                await self._on_success()

            logger.info(
                ("Ingestion message processed successfully: message_id=%s batch_id=%s "
                 "items_received=%d items_inserted=%d suggestions_generated=%d skus_not_found=%d"),
                message.message_id,
                message.batch_id,
                result.prices_received,
                result.prices_inserted,
                result.suggestions_generated,
                len(result.skus_not_found),
            )

            return ProcessingResult(
                success=True,
                message_id=str(message.message_id),
                batch_id=message.batch_id,
                items_processed=result.prices_received,
                items_inserted=result.prices_inserted,
                suggestions_generated=result.suggestions_generated,
                skus_not_found=result.skus_not_found,
            )

        except Exception as e:
            if self._on_failure is not None:
                await self._on_failure()
            logger.exception(
                "Failed to process ingestion message: message_id=%s batch_id=%s",
                message.message_id,
                message.batch_id,
            )
            return ProcessingResult(
                success=False,
                message_id=str(message.message_id),
                batch_id=message.batch_id,
                items_processed=0,
                items_inserted=0,
                suggestions_generated=0,
                skus_not_found=[],
                error_message=str(e),
            )

    def _transform_items(self, message: IngestionMessageV1) -> list[IngestItemDTO]:
        return [
            IngestItemDTO(
                sku=item.sku,
                competitor=item.competitor,
                price=item.price,
                collected_at=message.received_at,
            )
            for item in message.items
        ]
