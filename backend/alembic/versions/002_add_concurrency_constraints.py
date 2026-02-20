"""Add concurrency safety constraints

- competitor_prices: unique constraint (product_id, competitor_name, collected_at)
  for idempotent ON CONFLICT DO NOTHING
- price_suggestions: unique partial index on (product_id) WHERE status='pending'
  for atomic upsert via ON CONFLICT DO UPDATE

Revision ID: 002
Create Date: 2025-02-15
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa

if TYPE_CHECKING:
    from alembic.operations import Operations

from alembic import op  # type: ignore[attr-defined]

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_competitor_price_product_competitor_collected",
        "competitor_prices",
        ["product_id", "competitor_name", "collected_at"],
    )
    
    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX idx_suggestions_one_pending_per_product "
            + "ON price_suggestions (product_id) "
            + "WHERE status = 'pending'"
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text("DROP INDEX IF EXISTS idx_suggestions_one_pending_per_product")
    )
    op.drop_constraint(
        "uq_competitor_price_product_competitor_collected",
        "competitor_prices",
        type_="unique",
    )
