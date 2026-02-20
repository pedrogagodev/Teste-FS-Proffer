from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from app.domain.enums import SuggestionStatus


@dataclass
class Product:
    sku: str
    name: str
    cost_price: Decimal
    current_sales_price: Decimal
    id: UUID = field(default_factory=uuid4)
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class CompetitorPrice:
    product_id: UUID
    competitor_name: str
    price: Decimal
    collected_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)


@dataclass
class PriceSuggestion:
    product_id: UUID
    current_price: Decimal
    suggested_price: Decimal
    market_average: Decimal
    status: SuggestionStatus = SuggestionStatus.PENDING
    id: UUID = field(default_factory=uuid4)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    decided_at: datetime | None = None
    decided_by: str | None = None
