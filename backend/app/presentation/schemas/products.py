from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class ProductResponse(BaseModel):
    id: UUID
    sku: str
    name: str
    cost_price: Decimal
    current_sales_price: Decimal
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProductCreateRequest(BaseModel):
    sku: str = Field(..., max_length=20)
    name: str = Field(..., max_length=255)
    cost_price: Decimal = Field(..., gt=0)
    current_sales_price: Decimal = Field(..., gt=0)


class SeedResponse(BaseModel):
    status: str = "seeded"
    products_created: int
