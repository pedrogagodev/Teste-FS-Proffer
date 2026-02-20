"""
Application-layer DTOs — contracts between services and presentation.

These dataclasses define the inputs and outputs of each service,
decoupling the domain entities from the HTTP layer.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.domain.enums import SuggestionStatus
from app.domain.pricing_rules import PricingResult



@dataclass
class IngestItemDTO:
    sku: str
    competitor: str
    price: Decimal
    collected_at: datetime | None = None


@dataclass
class IngestResultDTO:
    prices_received: int
    prices_inserted: int
    suggestions_generated: int
    skus_not_found: list[str]
    details: list["EngineResultDTO"]



@dataclass
class EngineResultDTO:
    product_id: UUID
    sku: str
    pricing: PricingResult
    current_price: Decimal


@dataclass
class SuggestionOutputDTO:
    id: UUID
    product_id: UUID
    current_price: Decimal
    suggested_price: Decimal
    market_average: Decimal
    status: SuggestionStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None
    decided_at: datetime | None = None
    decided_by: str | None = None
    product_name: str | None = None
    sku: str | None = None
