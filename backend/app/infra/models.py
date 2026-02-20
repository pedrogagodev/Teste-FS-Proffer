import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.database import Base


class ProductModel(Base):
    __tablename__: str = "products"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sku: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    current_sales_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    competitor_prices: Mapped[list["CompetitorPriceModel"]] = relationship(
        back_populates="product", lazy="noload"
    )
    price_suggestions: Mapped[list["PriceSuggestionModel"]] = relationship(
        back_populates="product", lazy="noload"
    )

    def __repr__(self) -> str:
        return f"<Product sku={self.sku} name={self.name}>"


class CompetitorPriceModel(Base):
    __tablename__: str = "competitor_prices"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id"),
        nullable=False,
        index=True,
    )
    competitor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    product: Mapped["ProductModel"] = relationship(back_populates="competitor_prices")

    __table_args__: tuple[Any, ...] = (
        sa.UniqueConstraint(
            "product_id",
            "competitor_name",
            "collected_at",
            name="uq_competitor_price_product_competitor_collected",
        ),
        Index(
            "idx_competitor_prices_product_date",
            "product_id",
            collected_at.desc(),
        ),
        Index(
            "idx_competitor_prices_competitor",
            "competitor_name",
            collected_at.desc(),
        ),
    )

    def __repr__(self) -> str:
        return f"<CompetitorPrice product_id={self.product_id} competitor={self.competitor_name} price={self.price}>"


class PriceSuggestionModel(Base):
    __tablename__: str = "price_suggestions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id"),
        nullable=False,
    )
    current_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    suggested_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    market_average: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decided_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, server_default=func.now(), onupdate=func.now()
    )

    product: Mapped["ProductModel"] = relationship(back_populates="price_suggestions")

    __table_args__: tuple[Any, ...] = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="chk_suggestion_status",
        ),
        Index(
            "idx_suggestions_pending",
            "product_id",
            created_at.desc(),
            postgresql_where=(status == "pending"),
        ),
        Index(
            "idx_suggestions_product_status",
            "product_id",
            "status",
            created_at.desc(),
        ),
        Index(
            "idx_suggestions_one_pending_per_product",
            "product_id",
            unique=True,
            postgresql_where=(status == "pending"),
        ),
    )

    def __repr__(self) -> str:
        return f"<PriceSuggestion product_id={self.product_id} suggested={self.suggested_price} status={self.status}>"
