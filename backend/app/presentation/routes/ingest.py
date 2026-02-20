from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.application.dtos import IngestItemDTO, IngestResultDTO
from app.application.message_contracts import IngestionMessageV1, MessageItemV1
from app.infra.config import settings
from app.infra.messaging.base import MessagePublisher
from app.infra.security import verify_api_key
from app.presentation.dependencies import (
    get_message_publisher,
    IngestionServiceDep,
)
from app.presentation.schemas.ingest import IngestRequest

router = APIRouter(prefix="/prices", tags=["Ingestion"])
INGESTION_TOPIC = settings.ingestion_topic


@router.post(
    "/ingest",
    response_model=None,
    summary="Ingest competitor price batch",
    description=(
        "Receives a batch of competitor prices (max 500), validates the payload, "
        "publishes to messaging queue for async processing, and returns 202 Accepted."
    ),
    status_code=status.HTTP_202_ACCEPTED,
)
async def ingest_prices(
    payload: IngestRequest,
    ingestion_service: IngestionServiceDep,
    publisher: MessagePublisher = Depends(get_message_publisher),
    api_key: str = Depends(verify_api_key),
) -> JSONResponse:
    ingestion_id = uuid4()
    received_at = datetime.now(timezone.utc)
    batch_id = str(ingestion_id)
    item_count = len(payload.prices)

    if settings.emergency_sync_mode and item_count > settings.emergency_sync_mode_max_items:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Emergency mode: payload exceeds max {settings.emergency_sync_mode_max_items} items",
        )

    if settings.emergency_sync_mode:
        items = [
            IngestItemDTO(
                sku=item.sku,
                competitor=item.competitor,
                price=item.price,
            )
            for item in payload.prices
        ]
        result: IngestResultDTO = await ingestion_service.ingest(items)
        return JSONResponse(
            content={
                "status": "processed_sync",
                "ingestion_id": str(ingestion_id),
                "count": result.prices_received,
            },
            status_code=status.HTTP_200_OK,
        )

    message_items = [
        MessageItemV1(
            sku=item.sku,
            competitor=item.competitor,
            price=item.price,
        )
        for item in payload.prices
    ]

    message = IngestionMessageV1(
        schema_version="1.0",
        ingestion_id=ingestion_id,
        batch_id=batch_id,
        received_at=received_at,
        items=message_items,
        metadata={"source": "api", "count": len(message_items)},
    )

    try:
        await publisher.publish(INGESTION_TOPIC, message)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ingestion broker unavailable",
        )

    return JSONResponse(
        content={
            "status": "accepted",
            "ingestion_id": str(ingestion_id),
            "count": len(message_items),
        },
        status_code=status.HTTP_202_ACCEPTED,
    )
