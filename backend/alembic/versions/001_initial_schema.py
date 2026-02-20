"""Initial schema — products, competitor_prices, price_suggestions

Revision ID: 001
Create Date: 2025-02-14
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

if TYPE_CHECKING:
    from alembic.operations import Operations

from alembic import op  # type: ignore[attr-defined]

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("sku", sa.String(20), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("cost_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("current_sales_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_products_sku", "products", ["sku"])

    op.create_table(
        "competitor_prices",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("competitor_name", sa.String(255), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "idx_competitor_prices_product_date",
        "competitor_prices",
        ["product_id", sa.text("collected_at DESC")],
    )
    op.create_index(
        "idx_competitor_prices_competitor",
        "competitor_prices",
        ["competitor_name", sa.text("collected_at DESC")],
    )

    op.create_table(
        "price_suggestions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("current_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("suggested_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("market_average", sa.Numeric(10, 2), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_by", sa.String(255), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="chk_suggestion_status"),
    )
    op.create_index(
        "idx_suggestions_pending",
        "price_suggestions",
        ["product_id", sa.text("created_at DESC")],
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "idx_suggestions_product_status",
        "price_suggestions",
        ["product_id", "status", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_table("price_suggestions")
    op.drop_table("competitor_prices")
    op.drop_table("products")
