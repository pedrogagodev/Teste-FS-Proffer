import logging
from decimal import Decimal

from app.domain.entities import Product
from app.domain.interfaces import IProductRepository

logger = logging.getLogger(__name__)


class ProductAlreadyExistsError(Exception):
    sku: str

    def __init__(self, sku: str) -> None:
        self.sku = sku
        super().__init__(f"Product with SKU '{sku}' already exists")


class ProductService:
    _repo: IProductRepository

    def __init__(self, product_repo: IProductRepository) -> None:
        self._repo = product_repo

    async def list_all(self, *, limit: int = 50, offset: int = 0) -> list[Product]:
        return await self._repo.list_all(limit=limit, offset=offset)

    async def create(
        self, sku: str, name: str, cost_price: Decimal, current_sales_price: Decimal,
    ) -> Product:
        existing = await self._repo.get_by_sku(sku)
        if existing:
            raise ProductAlreadyExistsError(sku)

        product = Product(
            sku=sku,
            name=name,
            cost_price=cost_price,
            current_sales_price=current_sales_price,
        )
        created = await self._repo.create(product)
        logger.info("Product created: sku=%s name=%s", sku, name)
        return created
