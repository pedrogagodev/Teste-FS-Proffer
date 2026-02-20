from decimal import Decimal

from app.domain.entities import Product
from app.domain.interfaces import IProductRepository

SEED_PRODUCTS = [
    Product(sku="MED-101", name="Dipirona 500mg", cost_price=Decimal("3.00"), current_sales_price=Decimal("8.50")),
    Product(sku="MED-102", name="Vitamina C Efervescente", cost_price=Decimal("10.00"), current_sales_price=Decimal("25.00")),
    Product(sku="MED-103", name="Protetor Solar FPS 50", cost_price=Decimal("40.00"), current_sales_price=Decimal("60.00")),
]


async def seed_catalog(product_repo: IProductRepository) -> int:
    skus = [p.sku for p in SEED_PRODUCTS]
    existing = await product_repo.get_by_skus(skus)
    to_create = [p for p in SEED_PRODUCTS if p.sku not in existing]
    if to_create:
        _ = await product_repo.bulk_create(to_create)
    return len(to_create)
