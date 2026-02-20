from decimal import Decimal

from pydantic import BaseModel, Field


class CompetitorPriceInput(BaseModel):
    sku: str = Field(..., min_length=1, max_length=20, examples=["MED-101"])
    competitor: str = Field(..., min_length=1, max_length=255, examples=["Farmácia A"])
    price: Decimal = Field(..., gt=0, le=999999.99, examples=[5.00])


class IngestRequest(BaseModel):
    prices: list[CompetitorPriceInput] = Field(
        ..., min_length=1, max_length=500
    )


class SuggestionDetail(BaseModel):
    product_id: str
    sku: str
    current_price: Decimal
    suggested_price: Decimal
    market_average: Decimal
    safety_guard_applied: bool


class IngestResponse(BaseModel):
    status: str
    ingestion_id: str
    count: int
