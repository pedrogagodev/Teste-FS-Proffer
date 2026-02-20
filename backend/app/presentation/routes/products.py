from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.application.seed_service import seed_catalog
from app.domain.entities import Product
from app.infra.config import settings
from app.presentation.dependencies import ProductRepoDep, ProductServiceDep
from app.presentation.schemas.errors import ErrorResponse
from app.presentation.schemas.products import ProductCreateRequest, ProductResponse, SeedResponse

router = APIRouter(prefix="/products", tags=["Products"])


def _product_to_response(p: Product) -> ProductResponse:
    return ProductResponse(
        id=p.id,
        sku=p.sku,
        name=p.name,
        cost_price=p.cost_price,
        current_sales_price=p.current_sales_price,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get(
    "",
    response_model=list[ProductResponse],
    summary="List all products",
)
async def list_products(
    service: ProductServiceDep,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[ProductResponse]:
    products = await service.list_all(limit=limit, offset=offset)
    return [_product_to_response(p) for p in products]


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product",
    responses={409: {"model": ErrorResponse, "description": "SKU already exists"}},
)
async def create_product(
    payload: ProductCreateRequest,
    service: ProductServiceDep,
) -> ProductResponse:
    created = await service.create(
        sku=payload.sku,
        name=payload.name,
        cost_price=payload.cost_price,
        current_sales_price=payload.current_sales_price,
    )
    return _product_to_response(created)


@router.post(
    "/seed",
    response_model=SeedResponse,
    summary="Seed products from test data",
    description="Populates the database with the 3 products from the test specification. Skips already existing SKUs.",
)
async def seed_products(repo: ProductRepoDep) -> SeedResponse:
    if settings.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seed endpoint is disabled in production",
        )
    created_count = await seed_catalog(repo)
    return SeedResponse(products_created=created_count)
