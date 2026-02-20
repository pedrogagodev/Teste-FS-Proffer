"""Generate suggestions from existing competitor prices."""

import argparse
import asyncio
import logging
import os
from typing import Any
from uuid import UUID

import asyncpg
from rich.console import Console
from rich.progress import Progress

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
console = Console()


async def get_products_with_prices(conn: asyncpg.Connection) -> list[asyncpg.Record]:
    query = """
        SELECT DISTINCT p.id, p.sku, p.name, p.cost_price, p.current_sales_price
        FROM products p
        INNER JOIN competitor_prices cp ON cp.product_id = p.id
    """
    return await conn.fetch(query)


async def get_market_averages(
    conn: asyncpg.Connection, product_ids: list[UUID]
) -> dict[UUID, float]:
    if not product_ids:
        return {}
    
    query = """
        SELECT 
            product_id,
            AVG(price) as avg_price
        FROM competitor_prices
        WHERE product_id = ANY($1)
          AND collected_at >= NOW() - INTERVAL '24 hours'
        GROUP BY product_id
    """
    rows = await conn.fetch(query, product_ids)
    return {row["product_id"]: float(row["avg_price"]) for row in rows}


def calculate_suggested_price(market_average: float, cost_price: float) -> dict[str, Any]:
    suggested = market_average * 0.90
    minimum_price = cost_price * 1.05
    final_suggested = max(suggested, minimum_price)
    
    return {
        "market_average": round(market_average, 2),
        "suggested_price": round(final_suggested, 2),
        "rule_applied": "market_minus_10" if suggested >= minimum_price else "cost_plus_5",
    }


async def upsert_suggestion(
    conn: asyncpg.Connection,
    product_id: UUID,
    current_price: float,
    suggested_price: float,
    market_average: float,
) -> bool:
    query = """
        INSERT INTO price_suggestions (
            id, product_id, current_price, suggested_price, 
            market_average, status, created_at, updated_at
        ) VALUES (
            gen_random_uuid(), $1, $2, $3, $4, 'pending', NOW(), NOW()
        )
        ON CONFLICT (product_id) WHERE status = 'pending'
        DO UPDATE SET
            suggested_price = EXCLUDED.suggested_price,
            market_average = EXCLUDED.market_average,
            updated_at = NOW()
        RETURNING id
    """
    try:
        result = await conn.fetchval(query, product_id, current_price, suggested_price, market_average)
        return result is not None
    except Exception as e:
        logger.error(f"Failed to upsert suggestion for product {product_id}: {e}")
        return False


async def generate_suggestions(
    dsn: str, batch_size: int = 100
) -> dict[str, int]:
    conn = await asyncpg.connect(dsn)
    
    try:
        products = await get_products_with_prices(conn)
        total_products = len(products)
        
        if total_products == 0:
            console.print("[yellow]No products with competitor prices found.")
            return {"total_products": 0, "suggestions_created": 0, "errors": 0}
        
        console.print(f"[blue]Found {total_products} products with competitor prices")
        
        product_ids = [p["id"] for p in products]
        market_averages = await get_market_averages(conn, product_ids)
        
        console.print(f"[blue]Calculated market averages for {len(market_averages)} products")
        
        suggestions_created = 0
        errors = 0
        
        with Progress(console=console) as progress:
            task = progress.add_task("[green]Generating suggestions...", total=len(products))
            
            for product in products:
                product_id = product["id"]
                
                if product_id not in market_averages:
                    progress.advance(task)
                    continue
                
                market_avg = market_averages[product_id]
                cost_price = float(product["cost_price"])
                current_price = float(product["current_sales_price"])
                
                pricing = calculate_suggested_price(market_avg, cost_price)
                
                success = await upsert_suggestion(
                    conn,
                    product_id,
                    current_price,
                    pricing["suggested_price"],
                    pricing["market_average"],
                )
                
                if success:
                    suggestions_created += 1
                else:
                    errors += 1
                
                progress.advance(task)
        
        return {
            "total_products": total_products,
            "suggestions_created": suggestions_created,
            "errors": errors,
        }
    
    finally:
        await conn.close()


async def main() -> int:
    if not os.getenv("LOAD_TEST_ENVIRONMENT"):
        console.print("[red]ERROR: LOAD_TEST_ENVIRONMENT must be set to 'true'")
        console.print("[yellow]This script can only run in test environment")
        return 1
    
    parser = argparse.ArgumentParser(
        description="Generate suggestions from existing competitor prices"
    )
    parser.add_argument(
        "--dsn",
        type=str,
        default="postgresql://smartprice:smartprice@localhost:5432/smartprice",
        help="Database connection string",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Batch size for processing (default: 100)",
    )
    
    args = parser.parse_args()
    
    console.print("[bold blue]SmartPrice Suggestion Generator")
    console.print("=" * 50)
    
    try:
        stats = await generate_suggestions(args.dsn, args.batch_size)
        
        console.print("\n[bold green]=" * 50)
        console.print("GENERATION COMPLETE")
        console.print("=" * 50)
        console.print(f"Products processed: {stats['total_products']}")
        console.print(f"Suggestions created: {stats['suggestions_created']}")
        if stats['errors'] > 0:
            console.print(f"[red]Errors: {stats['errors']}")
        console.print("=" * 50)
        
        return 0
    
    except Exception as e:
        console.print(f"[red]Error: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
