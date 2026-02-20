import logging
from uuid import UUID

from app.application.dtos import SuggestionOutputDTO
from app.domain.entities import PriceSuggestion, Product
from app.domain.enums import SuggestionStatus
from app.domain.interfaces import IPriceSuggestionRepository, IProductRepository

logger = logging.getLogger(__name__)


class SuggestionNotFoundError(Exception):
    suggestion_id: UUID

    def __init__(self, suggestion_id: UUID) -> None:
        self.suggestion_id = suggestion_id
        super().__init__(f"Suggestion {suggestion_id} not found")


class SuggestionNotPendingError(Exception):
    suggestion_id: UUID
    current_status: str

    def __init__(self, suggestion_id: UUID, current_status: str) -> None:
        self.suggestion_id = suggestion_id
        self.current_status = current_status
        super().__init__(
            f"Suggestion {suggestion_id} is '{current_status}', expected 'pending'"
        )


class SuggestionService:
    _suggestion_repo: IPriceSuggestionRepository
    _product_repo: IProductRepository

    def __init__(
        self,
        suggestion_repo: IPriceSuggestionRepository,
        product_repo: IProductRepository,
    ) -> None:
        self._suggestion_repo = suggestion_repo
        self._product_repo = product_repo

    async def list_by_status(
        self, status: SuggestionStatus, *, limit: int = 50, offset: int = 0,
    ) -> list[SuggestionOutputDTO]:
        suggestions = await self._suggestion_repo.list_by_status(
            status, limit=limit, offset=offset,
        )

        product_ids = list({s.product_id for s in suggestions})
        products = await self._product_repo.get_by_ids(product_ids)

        return [
            self._to_dto(s, products.get(s.product_id))
            for s in suggestions
        ]

    async def count_by_status(self, status: SuggestionStatus) -> int:
        return await self._suggestion_repo.count_by_status(status)

    async def approve(
        self,
        suggestion_id: UUID,
        decided_by: str = "manager",
    ) -> SuggestionOutputDTO:
        suggestion = await self._suggestion_repo.get_by_id(
            suggestion_id, for_update=True,
        )
        if suggestion is None:
            raise SuggestionNotFoundError(suggestion_id)

        if suggestion.status != SuggestionStatus.PENDING:
            raise SuggestionNotPendingError(suggestion_id, suggestion.status.value)

        await self._product_repo.update_price(
            suggestion.product_id,
            suggestion.suggested_price,
        )

        await self._suggestion_repo.update_status(
            suggestion_id,
            SuggestionStatus.APPROVED,
            decided_by=decided_by,
        )

        logger.info(
            "Suggestion %s approved — product %s price updated to %s",
            suggestion_id,
            suggestion.product_id,
            suggestion.suggested_price,
        )

        suggestion.status = SuggestionStatus.APPROVED
        suggestion.decided_by = decided_by
        return self._to_dto(suggestion)

    async def reject(
        self,
        suggestion_id: UUID,
        decided_by: str = "manager",
    ) -> SuggestionOutputDTO:
        suggestion = await self._suggestion_repo.get_by_id(
            suggestion_id, for_update=True,
        )
        if suggestion is None:
            raise SuggestionNotFoundError(suggestion_id)

        if suggestion.status != SuggestionStatus.PENDING:
            raise SuggestionNotPendingError(suggestion_id, suggestion.status.value)

        await self._suggestion_repo.update_status(
            suggestion_id,
            SuggestionStatus.REJECTED,
            decided_by=decided_by,
        )

        logger.info("Suggestion %s rejected", suggestion_id)

        suggestion.status = SuggestionStatus.REJECTED
        suggestion.decided_by = decided_by
        return self._to_dto(suggestion)

    @staticmethod
    def _to_dto(
        entity: PriceSuggestion,
        product: "Product | None" = None,
    ) -> SuggestionOutputDTO:
        return SuggestionOutputDTO(
            id=entity.id,
            product_id=entity.product_id,
            current_price=entity.current_price,
            suggested_price=entity.suggested_price,
            market_average=entity.market_average,
            status=entity.status,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            decided_at=entity.decided_at,
            decided_by=entity.decided_by,
            product_name=product.name if product else None,
            sku=product.sku if product else None,
        )
