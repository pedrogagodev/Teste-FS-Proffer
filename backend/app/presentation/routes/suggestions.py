from uuid import UUID

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.domain.enums import SuggestionStatus
from app.infra.security import verify_api_key
from app.presentation.dependencies import SuggestionServiceDep
from app.presentation.schemas.errors import ErrorResponse
from app.presentation.schemas.suggestions import ApproveRejectResponse, PriceSuggestionResponse, SuggestionStatsResponse

router = APIRouter(
    prefix="/suggestions",
    tags=["Suggestions"],
    dependencies=[Depends(verify_api_key)],
)


@router.get(
    "/stats",
    response_model=SuggestionStatsResponse,
    summary="Get suggestion statistics",
    description="Returns statistics about price suggestions, including total pending count.",
)
async def get_suggestions_stats(
    service: SuggestionServiceDep,
) -> SuggestionStatsResponse:
    total_pending = await service.count_by_status(SuggestionStatus.PENDING)
    return SuggestionStatsResponse(
        total_pending=total_pending,
        status="pending",
    )


@router.get(
    "",
    response_model=list[PriceSuggestionResponse],
    summary="List price suggestions",
    description="List price suggestions filtered by status. Defaults to pending.",
)
async def list_suggestions(
    service: SuggestionServiceDep,
    status_filter: SuggestionStatus = Query(
        default=SuggestionStatus.PENDING,
        alias="status",
        description="Filter by suggestion status",
    ),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[PriceSuggestionResponse]:
    dtos = await service.list_by_status(status_filter, limit=limit, offset=offset)

    return [
        PriceSuggestionResponse(
            id=dto.id,
            product_id=dto.product_id,
            product_name=dto.product_name,
            sku=dto.sku,
            current_price=dto.current_price,
            suggested_price=dto.suggested_price,
            market_average=dto.market_average,
            status=dto.status.value,
            created_at=dto.created_at,
            updated_at=dto.updated_at,
            decided_at=dto.decided_at,
            decided_by=dto.decided_by,
        )
        for dto in dtos
    ]


@router.post(
    "/{suggestion_id}/approve",
    response_model=ApproveRejectResponse,
    summary="Approve a price suggestion",
    description=(
        "Approves a pending suggestion: updates the product's sales price "
        "to the suggested price and marks the suggestion as approved."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Suggestion not found"},
        409: {"model": ErrorResponse, "description": "Suggestion is not pending"},
    },
)
async def approve_suggestion(
    suggestion_id: UUID,
    service: SuggestionServiceDep,
) -> ApproveRejectResponse:
    dto = await service.approve(suggestion_id)
    return ApproveRejectResponse(
        id=dto.id,
        status=dto.status.value,
        message="Price suggestion approved and product price updated",
    )


@router.post(
    "/{suggestion_id}/reject",
    response_model=ApproveRejectResponse,
    summary="Reject a price suggestion",
    responses={
        404: {"model": ErrorResponse, "description": "Suggestion not found"},
        409: {"model": ErrorResponse, "description": "Suggestion is not pending"},
    },
)
async def reject_suggestion(
    suggestion_id: UUID,
    service: SuggestionServiceDep,
) -> ApproveRejectResponse:
    dto = await service.reject(suggestion_id)
    return ApproveRejectResponse(
        id=dto.id,
        status=dto.status.value,
        message="Price suggestion rejected",
    )
