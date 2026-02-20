from decimal import Decimal
from uuid import UUID

from app.application.dtos import EngineResultDTO
from app.domain.entities import Product
from app.domain.pricing_rules import calculate_suggested_price


def calculate_suggestions(
    products: dict[UUID, Product],
    market_averages: dict[UUID, Decimal],
) -> list[EngineResultDTO]:
    results: list[EngineResultDTO] = []

    for product_id, avg_price in market_averages.items():
        product = products.get(product_id)
        if product is None:
            continue

        pricing = calculate_suggested_price(
            market_average=avg_price,
            cost_price=product.cost_price,
        )

        results.append(
            EngineResultDTO(
                product_id=product_id,
                sku=product.sku,
                pricing=pricing,
                current_price=product.current_sales_price,
            )
        )

    return results
