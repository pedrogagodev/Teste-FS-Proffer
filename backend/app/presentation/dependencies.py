from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ingestion_service import IngestionService
from app.application.product_service import ProductService
from app.application.suggestion_service import SuggestionService
from app.infra.database import async_session_factory
from app.infra.messaging.base import MessagePublisher
from app.infra.repositories import (
    CompetitorPriceRepository,
    PriceSuggestionRepository,
    ProductRepository,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


DBSession = Annotated[AsyncSession, Depends(get_db)]


def get_product_repo(session: Annotated[AsyncSession, Depends(get_db)]) -> ProductRepository:
    return ProductRepository(session)


def get_competitor_price_repo(session: Annotated[AsyncSession, Depends(get_db)]) -> CompetitorPriceRepository:
    return CompetitorPriceRepository(session)


def get_suggestion_repo(session: Annotated[AsyncSession, Depends(get_db)]) -> PriceSuggestionRepository:
    return PriceSuggestionRepository(session)


ProductRepoDep = Annotated[ProductRepository, Depends(get_product_repo)]
CompetitorPriceRepoDep = Annotated[CompetitorPriceRepository, Depends(get_competitor_price_repo)]
SuggestionRepoDep = Annotated[PriceSuggestionRepository, Depends(get_suggestion_repo)]


def get_ingestion_service(
    product_repo: ProductRepoDep,
    competitor_price_repo: CompetitorPriceRepoDep,
    suggestion_repo: SuggestionRepoDep,
) -> IngestionService:
    return IngestionService(product_repo, competitor_price_repo, suggestion_repo)


def get_suggestion_service(
    suggestion_repo: SuggestionRepoDep,
    product_repo: ProductRepoDep,
) -> SuggestionService:
    return SuggestionService(suggestion_repo, product_repo)


def get_product_service(product_repo: ProductRepoDep) -> ProductService:
    return ProductService(product_repo)


IngestionServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]
SuggestionServiceDep = Annotated[SuggestionService, Depends(get_suggestion_service)]
ProductServiceDep = Annotated[ProductService, Depends(get_product_service)]


_message_publisher: MessagePublisher | None = None


def set_message_publisher(publisher: MessagePublisher | None) -> None:
    global _message_publisher
    _message_publisher = publisher


def get_message_publisher() -> MessagePublisher:
    if _message_publisher is None:
        raise RuntimeError(
            "MessagePublisher not configured. "
            "Call set_message_publisher() during app startup."
        )
    return _message_publisher


PublisherDep = Annotated[MessagePublisher, Depends(get_message_publisher)]
