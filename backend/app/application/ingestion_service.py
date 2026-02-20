import logging
from datetime import datetime, timezone

from app.application.dtos import IngestItemDTO, IngestResultDTO
from app.application.pricing_engine import calculate_suggestions
from app.domain.entities import CompetitorPrice, PriceSuggestion
from app.domain.interfaces import (
    ICompetitorPriceRepository,
    IPriceSuggestionRepository,
    IProductRepository,
)

logger = logging.getLogger(__name__)


class IngestionService:
    _product_repo: IProductRepository
    _competitor_price_repo: ICompetitorPriceRepository
    _suggestion_repo: IPriceSuggestionRepository

    def __init__(
        self,
        product_repo: IProductRepository,
        competitor_price_repo: ICompetitorPriceRepository,
        suggestion_repo: IPriceSuggestionRepository,
    ) -> None:
        self._product_repo = product_repo
        self._competitor_price_repo = competitor_price_repo
        self._suggestion_repo = suggestion_repo

    async def ingest(self, items: list[IngestItemDTO]) -> IngestResultDTO:
        if not items:
            return IngestResultDTO(
                prices_received=0,
                prices_inserted=0,
                suggestions_generated=0,
                skus_not_found=[],
                details=[],
            )

        unique_skus = list({item.sku for item in items})
        products_by_sku = await self._product_repo.get_by_skus(unique_skus)

        skus_not_found = [sku for sku in unique_skus if sku not in products_by_sku]
        if skus_not_found:
            logger.warning("SKUs not found in catalog: %s", skus_not_found)

        competitor_prices: list[CompetitorPrice] = []

        for item in items:
            product = products_by_sku.get(item.sku)
            if product is None:
                continue

            collected_at = item.collected_at or datetime.now(timezone.utc)
            competitor_prices.append(
                CompetitorPrice(
                    product_id=product.id,
                    competitor_name=item.competitor,
                    price=item.price,
                    collected_at=collected_at,
                )
            )

        inserted_count = await self._competitor_price_repo.bulk_insert(competitor_prices)

        logger.info(
            "Bulk insert: %d/%d competitor prices inserted",
            inserted_count,
            len(competitor_prices),
        )

        product_ids = list({cp.product_id for cp in competitor_prices})
        market_averages = await self._competitor_price_repo.get_market_averages(
            product_ids
        )

        products_by_id = {p.id: p for p in products_by_sku.values()}
        engine_results = calculate_suggestions(products_by_id, market_averages)

        suggestions_count = 0
        for result in engine_results:
            product = products_by_id[result.product_id]
            suggestion = PriceSuggestion(
                product_id=result.product_id,
                current_price=product.current_sales_price,
                suggested_price=result.pricing.suggested_price,
                market_average=result.pricing.market_average,
            )
            await self._suggestion_repo.upsert_pending_for_product(suggestion)
            suggestions_count += 1

        logger.info(
            "Pricing engine: %d suggestions generated/updated",
            suggestions_count,
        )

        return IngestResultDTO(
            prices_received=len(items),
            prices_inserted=inserted_count,
            suggestions_generated=suggestions_count,
            skus_not_found=skus_not_found,
            details=engine_results,
        )
