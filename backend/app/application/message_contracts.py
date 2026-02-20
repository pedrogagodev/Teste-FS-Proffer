from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4
from pydantic import BaseModel, Field, ConfigDict


class MessageItemV1(BaseModel):
    sku: str = Field(..., min_length=1, max_length=20)
    competitor: str = Field(..., min_length=1, max_length=255)
    price: Decimal = Field(..., gt=0, le=999999.99)


class IngestionMessageV1(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = Field("1.0", pattern=r"^1\.\d+$")
    message_id: UUID = Field(default_factory=uuid4)
    ingestion_id: UUID
    batch_id: str = Field(..., min_length=1)
    received_at: datetime
    items: list[MessageItemV1] = Field(..., min_length=1, max_length=500)
    metadata: dict[str, Any] = Field(default_factory=dict)
