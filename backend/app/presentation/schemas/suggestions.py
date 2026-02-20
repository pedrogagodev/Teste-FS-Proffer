from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class PriceSuggestionResponse(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str | None = None
    sku: str | None = None
    current_price: Decimal
    suggested_price: Decimal
    market_average: Decimal
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    decided_at: datetime | None = None
    decided_by: str | None = None


class ApproveRejectResponse(BaseModel):
    id: UUID
    status: str
    message: str


class SuggestionStatsResponse(BaseModel):
    total_pending: int
    status: str
