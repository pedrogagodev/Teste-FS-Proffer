from abc import ABC, abstractmethod
from decimal import Decimal
from uuid import UUID

from app.domain.entities import CompetitorPrice, PriceSuggestion, Product
from app.domain.enums import SuggestionStatus


class IProductRepository(ABC):
    @abstractmethod
    async def get_by_sku(self, sku: str) -> Product | None: ...

    @abstractmethod
    async def get_by_skus(self, skus: list[str]) -> dict[str, Product]: ...

    @abstractmethod
    async def get_by_id(self, product_id: UUID) -> Product | None: ...

    @abstractmethod
    async def get_by_ids(self, product_ids: list[UUID]) -> dict[UUID, Product]: ...

    @abstractmethod
    async def list_all(self, *, limit: int = 50, offset: int = 0) -> list[Product]: ...

    @abstractmethod
    async def create(self, product: Product) -> Product: ...

    @abstractmethod
    async def update_price(self, product_id: UUID, new_price: Decimal) -> None: ...

    @abstractmethod
    async def bulk_create(self, products: list[Product]) -> list[Product]: ...


class ICompetitorPriceRepository(ABC):
    @abstractmethod
    async def bulk_insert(self, prices: list[CompetitorPrice]) -> int: ...

    @abstractmethod
    async def get_market_averages(
        self, product_ids: list[UUID], hours: int = 24
    ) -> dict[UUID, Decimal]:
        ...


class IPriceSuggestionRepository(ABC):
    @abstractmethod
    async def upsert_pending_for_product(self, suggestion: PriceSuggestion) -> PriceSuggestion: ...

    @abstractmethod
    async def list_by_status(
        self, status: SuggestionStatus, *, limit: int = 50, offset: int = 0,
    ) -> list[PriceSuggestion]: ...

    @abstractmethod
    async def count_by_status(self, status: SuggestionStatus) -> int: ...

    @abstractmethod
    async def get_by_id(
        self, suggestion_id: UUID, *, for_update: bool = False,
    ) -> PriceSuggestion | None: ...

    @abstractmethod
    async def update_status(
        self,
        suggestion_id: UUID,
        status: SuggestionStatus,
        decided_by: str | None = None,
    ) -> None: ...
