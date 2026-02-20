from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from app.application.dtos import IngestItemDTO
from app.application.ingestion_service import IngestionService
from app.domain.entities import Product
from app.domain.enums import SuggestionStatus


@pytest.mark.asyncio
async def test_ingestion_service_upserts_pending_suggestion_after_pricing() -> None:
    product = Product(
        sku="MED-101",
        name="Dipirona",
        cost_price=Decimal("10.00"),
        current_sales_price=Decimal("12.00"),
    )

    product_repo = AsyncMock()
    product_repo.get_by_skus.return_value = {product.sku: product}

    competitor_price_repo = AsyncMock()
    competitor_price_repo.bulk_insert.return_value = 1
    competitor_price_repo.get_market_averages.return_value = {product.id: Decimal("20.00")}

    suggestion_repo = AsyncMock()
    suggestion_repo.upsert_pending_for_product.return_value = None

    service = IngestionService(
        product_repo=product_repo,
        competitor_price_repo=competitor_price_repo,
        suggestion_repo=suggestion_repo,
    )

    result = await service.ingest(
        [
            IngestItemDTO(
                sku="MED-101",
                competitor="Farmacia A",
                price=Decimal("20.00"),
            )
        ]
    )

    suggestion_repo.upsert_pending_for_product.assert_awaited_once()
    upserted = suggestion_repo.upsert_pending_for_product.await_args.args[0]
    assert upserted.product_id == product.id
    assert upserted.current_price == Decimal("12.00")
    assert upserted.market_average == Decimal("20.00")
    assert upserted.suggested_price == Decimal("18.00")
    assert upserted.status == SuggestionStatus.PENDING
    assert result.suggestions_generated == 1
