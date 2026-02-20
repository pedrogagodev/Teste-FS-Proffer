from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import CompetitorPrice, PriceSuggestion, Product
from app.domain.enums import SuggestionStatus
from app.domain.interfaces import (
    ICompetitorPriceRepository,
    IPriceSuggestionRepository,
    IProductRepository,
)
from app.infra.models import CompetitorPriceModel, PriceSuggestionModel, ProductModel


class ProductRepository(IProductRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session

    async def get_by_sku(self, sku: str) -> Product | None:
        stmt = select(ProductModel).where(ProductModel.sku == sku)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_entity(row) if row else None

    async def get_by_skus(self, skus: list[str]) -> dict[str, Product]:
        stmt = select(ProductModel).where(ProductModel.sku.in_(skus))
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return {row.sku: self._to_entity(row) for row in rows}

    async def get_by_id(self, product_id: UUID) -> Product | None:
        stmt = select(ProductModel).where(ProductModel.id == product_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_entity(row) if row else None

    async def list_all(self, *, limit: int = 50, offset: int = 0) -> list[Product]:
        stmt = (
            select(ProductModel)
            .order_by(ProductModel.name)
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return [self._to_entity(row) for row in result.scalars().all()]

    async def create(self, product: Product) -> Product:
        model = ProductModel(
            id=product.id,
            sku=product.sku,
            name=product.name,
            cost_price=product.cost_price,
            current_sales_price=product.current_sales_price,
        )
        self._session.add(model)
        await self._session.flush()
        return self._to_entity(model)

    async def bulk_create(self, products: list[Product]) -> list[Product]:
        models = [
            ProductModel(
                id=p.id,
                sku=p.sku,
                name=p.name,
                cost_price=p.cost_price,
                current_sales_price=p.current_sales_price,
            )
            for p in products
        ]
        self._session.add_all(models)
        await self._session.flush()
        return [self._to_entity(m) for m in models]

    async def get_by_ids(self, product_ids: list[UUID]) -> dict[UUID, Product]:
        if not product_ids:
            return {}
        stmt = select(ProductModel).where(ProductModel.id.in_(product_ids))
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return {row.id: self._to_entity(row) for row in rows}

    async def update_price(self, product_id: UUID, new_price: Decimal) -> None:
        stmt = (
            update(ProductModel)
            .where(ProductModel.id == product_id)
            .values(current_sales_price=new_price, updated_at=func.now())
        )
        _ = await self._session.execute(stmt)

    @staticmethod
    def _to_entity(model: ProductModel) -> Product:
        return Product(
            id=model.id,
            sku=model.sku,
            name=model.name,
            cost_price=Decimal(str(model.cost_price)),
            current_sales_price=Decimal(str(model.current_sales_price)),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


from sqlalchemy.engine import CursorResult

class CompetitorPriceRepository(ICompetitorPriceRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session

    async def bulk_insert(self, prices: list[CompetitorPrice]) -> int:
        if not prices:
            return 0

        values = [
            {
                "id": p.id,
                "product_id": p.product_id,
                "competitor_name": p.competitor_name,
                "price": p.price,
                "collected_at": p.collected_at or func.now(),
            }
            for p in prices
        ]

        stmt = pg_insert(CompetitorPriceModel).values(values)
        stmt = stmt.on_conflict_do_nothing(
            index_elements=["product_id", "competitor_name", "collected_at"],
        )
        result = await self._session.execute(stmt)
        return getattr(result, 'rowcount', None) or 0

    async def get_market_averages(
        self, product_ids: list[UUID], hours: int = 24
    ) -> dict[UUID, Decimal]:
        if not product_ids:
            return {}

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

        stmt = (
            select(
                CompetitorPriceModel.product_id,
                func.avg(CompetitorPriceModel.price).label("market_average"),
            )
            .where(
                CompetitorPriceModel.product_id.in_(product_ids),
                CompetitorPriceModel.collected_at > cutoff,
            )
            .group_by(CompetitorPriceModel.product_id)
        )

        result = await self._session.execute(stmt)
        rows = result.all()
        return {
            row.product_id: Decimal(str(row.market_average))
            for row in rows
        }


class PriceSuggestionRepository(IPriceSuggestionRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session


    async def upsert_pending_for_product(
        self, suggestion: PriceSuggestion
    ) -> PriceSuggestion:
        stmt = pg_insert(PriceSuggestionModel).values(
            id=suggestion.id,
            product_id=suggestion.product_id,
            current_price=suggestion.current_price,
            suggested_price=suggestion.suggested_price,
            market_average=suggestion.market_average,
            status=SuggestionStatus.PENDING.value,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["product_id"],
            index_where=PriceSuggestionModel.status == SuggestionStatus.PENDING.value,
            set_={
                "suggested_price": stmt.excluded.suggested_price,
                "market_average": stmt.excluded.market_average,
                "current_price": stmt.excluded.current_price,
                "updated_at": func.now(),
            },
        ).returning(PriceSuggestionModel)

        result = await self._session.execute(stmt)
        row = result.scalar_one()
        return self._to_entity(row)

    async def list_by_status(
        self, status: SuggestionStatus, *, limit: int = 50, offset: int = 0,
    ) -> list[PriceSuggestion]:
        stmt = (
            select(PriceSuggestionModel)
            .where(PriceSuggestionModel.status == status.value)
            .order_by(PriceSuggestionModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return [self._to_entity(row) for row in result.scalars().all()]

    async def count_by_status(self, status: SuggestionStatus) -> int:
        stmt = (
            select(func.count())
            .select_from(PriceSuggestionModel)
            .where(PriceSuggestionModel.status == status.value)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() or 0

    async def get_by_id(
        self, suggestion_id: UUID, *, for_update: bool = False,
    ) -> PriceSuggestion | None:
        stmt = select(PriceSuggestionModel).where(
            PriceSuggestionModel.id == suggestion_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_entity(row) if row else None

    async def update_status(
        self,
        suggestion_id: UUID,
        status: SuggestionStatus,
        decided_by: str | None = None,
    ) -> None:
        stmt = (
            update(PriceSuggestionModel)
            .where(PriceSuggestionModel.id == suggestion_id)
            .values(
                status=status.value,
                decided_at=func.now(),
                decided_by=decided_by,
            )
        )
        _ = await self._session.execute(stmt)

    @staticmethod
    def _to_entity(model: PriceSuggestionModel) -> PriceSuggestion:
        return PriceSuggestion(
            id=model.id,
            product_id=model.product_id,
            current_price=Decimal(str(model.current_price)),
            suggested_price=Decimal(str(model.suggested_price)),
            market_average=Decimal(str(model.market_average)),
            status=SuggestionStatus(model.status),
            created_at=model.created_at,
            decided_at=model.decided_at,
            decided_by=model.decided_by,
            updated_at=model.updated_at,
        )
