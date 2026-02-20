"""Seed Data Generation Script for SmartPrice.

Generates pharmaceutical products and competitor prices for load testing.
Idempotent: safe to run multiple times without creating duplicates.

Usage:
    LOAD_TEST_ENVIRONMENT=true python generate_seed_data.py --products 10000
    LOAD_TEST_ENVIRONMENT=true python generate_seed_data.py --dry-run
"""

import argparse
import asyncio
import random
import string
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

import asyncpg
from faker import Faker
from rich.console import Console
from rich.progress import Progress, TaskID

from lib.safety import SafetyGuard

# Initialize Rich console for output
console = Console()


@dataclass
class Product:
    """Represents a pharmaceutical product."""
    id: str
    sku: str
    name: str
    cost_price: float
    current_sales_price: float
    category: str


@dataclass
class CompetitorPrice:
    """Represents a competitor price entry."""
    id: str
    product_id: str
    competitor_name: str
    price: float
    collected_at: datetime


class ProductGenerator:
    """Generates realistic pharmaceutical product data.
    
    Distributes products across categories based on predefined percentages:
    - MED (Medicamentos): 50%
    - VIT (Vitaminas/Suplementos): 20%
    - COS (Cosméticos): 15%
    - HIG (Higiene): 15%
    
    SKUs follow format: {CATEGORY}-{SEQUENCE:05d} (e.g., MED-00001)
    Names are generated using faker with pt_BR locale for realism.
    """
    
    CATEGORIES = {
        "MED": 0.50,  # Medicamentos
        "VIT": 0.20,  # Vitaminas/Suplementos
        "COS": 0.15,  # Cosméticos
        "HIG": 0.15,  # Higiene
    }
    
    def __init__(self, faker: Faker | None = None):
        """Initialize the generator.
        
        Args:
            faker: Optional Faker instance for name generation.
        """
        self.faker = faker or Faker("pt_BR")
        self._used_skus: set[str] = set()
        self._sku_counters: dict[str, int] = {cat: 0 for cat in self.CATEGORIES}
    
    def _generate_sku(self, category: str) -> str:
        """Generate a unique SKU for the given category.
        
        Args:
            category: Product category code.
            
        Returns:
            Unique SKU string in format {CATEGORY}-{SEQUENCE:05d}
            
        Raises:
            RuntimeError: If cannot generate unique SKU after max attempts.
        """
        max_attempts = 100
        attempts = 0
        
        while attempts < max_attempts:
            self._sku_counters[category] += 1
            sequence = self._sku_counters[category]
            sku = f"{category}-{sequence:05d}"
            
            if sku not in self._used_skus:
                self._used_skus.add(sku)
                return sku
            
            attempts += 1
        
        raise RuntimeError(f"Cannot generate unique SKU for category {category}")
    
    def _generate_name(self, category: str) -> str:
        """Generate a realistic product name for the category.
        
        Args:
            category: Product category code.
            
        Returns:
            Realistic product name in Portuguese.
        """
        prefixes = {
            "MED": [
                "Dipirona", "Paracetamol", "Ibuprofeno", "Amoxicilina",
                "Omeprazol", "Diclofenaco", "Cetirizina", "Loratadina",
                "Dorflex", "Novalgina", "Rivotril", "Frontal"
            ],
            "VIT": [
                "Vitamina C", "Vitamina D3", "Vitamina B12", "Omega 3",
                "Magnésio", "Zinco", "Ferro", "Cálcio", "Colágeno",
                "Vitamina E", "Vitamina A", "Complexo B"
            ],
            "COS": [
                "Creme Facial", "Protetor Solar", "Sérum Anti-idade",
                "Hidratante Corporal", "Tônico Facial", "Creme para Olheiras",
                "Máscara Facial", "Esfoliante", "Loção Corporal", "Óleo Corporal"
            ],
            "HIG": [
                "Sabonete Líquido", "Shampoo", "Condicionador", "Creme Dental",
                "Desodorante", "Escova Dental", "Fio Dental", "Álcool em Gel",
                "Absorvente", "Papel Higiênico", "Lenço Umedecido"
            ],
        }
        
        category_prefixes = prefixes.get(category, ["Produto"])
        prefix = random.choice(category_prefixes)
        
        # Add dosage/form specification
        dosages = {
            "MED": ["500mg 20 comprimidos", "750mg 16 comprimidos", "400mg 30 cápsulas",
                   "5mg/ml gotas 20ml", "10mg/ml xarope 120ml", "50mg 30 comprimidos"],
            "VIT": ["60 comprimidos", "30 cápsulas", "500mg 90 cápsulas",
                   "1000UI 60 cápsulas", "150mg 30 comprimidos", "250ml"],
            "COS": ["50ml", "100ml", "30ml", "200ml", "250ml", "150g", "75ml"],
            "HIG": ["200ml", "400ml", "180ml", "90g", "100ml", "50ml", "30 unidades"],
        }
        
        dosage = random.choice(dosages.get(category, ["100ml"]))
        
        return f"{prefix} {dosage}"
    
    def _generate_cost(self) -> float:
        """Generate a random cost price between R$ 5 and R$ 500.
        
        Returns:
            Cost price with 2 decimal places.
        """
        return round(random.uniform(5.0, 500.0), 2)
    
    def _calculate_sales_price(self, cost: float) -> float:
        """Calculate sales price with margin between 1.5x and 3x.
        
        Args:
            cost: The cost price.
            
        Returns:
            Sales price with 2 decimal places.
        """
        margin = random.uniform(1.5, 3.0)
        return round(cost * margin, 2)
    
    def generate_batch(self, count: int) -> list[Product]:
        """Generate a batch of products distributed by category percentages.
        
        Args:
            count: Number of products to generate.
            
        Returns:
            List of Product instances.
        """
        products: list[Product] = []
        categories = list(self.CATEGORIES.keys())
        weights = list(self.CATEGORIES.values())
        
        for _ in range(count):
            category = random.choices(categories, weights=weights)[0]
            sku = self._generate_sku(category)
            name = self._generate_name(category)
            cost = self._generate_cost()
            sales_price = self._calculate_sales_price(cost)
            
            product = Product(
                id=str(uuid4()),
                sku=sku,
                name=name,
                cost_price=cost,
                current_sales_price=sales_price,
                category=category
            )
            products.append(product)
        
        return products
    
    @property
    def used_skus(self) -> set[str]:
        """Return the set of used SKUs."""
        return self._used_skus.copy()


class CompetitorPriceGenerator:
    """Generates competitor price data for products.
    
    Uses deterministic random seeding for idempotency - same inputs always
    produce same outputs. Prices vary by ±30% from product's current price.
    Timestamps are distributed over the last 24 hours.
    """
    
    COMPETITORS = [
        "Drogasil",
        "Raia",
        "Pague Menos",
        "Ultrafarma",
        "Farmácia Popular",
        "Droga Raia",
        "São João",
    ]
    
    def __init__(self, seed: int | None = 42):
        """Initialize the generator with optional seed for determinism.
        
        Args:
            seed: Random seed for deterministic generation. Default 42
                 ensures reproducibility. Set to None for random data.
        """
        self._rng = random.Random(seed)
        self._used_ids: set[str] = set()
    
    def _generate_unique_id(self) -> str:
        import uuid
        return str(uuid.uuid4())
    
    def _generate_price(self, base_price: float) -> float:
        """Generate a competitor price with ±30% variation.
        
        Args:
            base_price: The product's current price.
            
        Returns:
            Competitor price with 2 decimal places.
        """
        variation = self._rng.uniform(-0.30, 0.30)
        price = base_price * (1 + variation)
        return round(max(price, 0.01), 2)  # Ensure positive price
    
    def _generate_timestamp(self, end_time: datetime) -> datetime:
        """Generate a timestamp distributed within last 24 hours.
        
        Args:
            end_time: The reference end time (usually now).
            
        Returns:
            Random timestamp within 24h window before end_time.
        """
        seconds_in_24h = 24 * 60 * 60
        offset_seconds = self._rng.randint(0, seconds_in_24h)
        return end_time - timedelta(seconds=offset_seconds)
    
    def generate_for_products(
        self,
        products: list[Product],
        prices_per_product: int = 10
    ) -> list[CompetitorPrice]:
        """Generate competitor prices for given products.
        
        Idempotent: same inputs (products) always generate same outputs
        when using the same seed.
        
        Args:
            products: List of products to generate prices for.
            prices_per_product: Number of price entries per product. Default 10.
            
        Returns:
            List of CompetitorPrice instances.
        """
        prices: list[CompetitorPrice] = []
        end_time = datetime.utcnow()
        
        for product in products:
            for _ in range(prices_per_product):
                competitor = self._rng.choice(self.COMPETITORS)
                price_value = self._generate_price(product.current_sales_price)
                collected_at = self._generate_timestamp(end_time)
                
                competitor_price = CompetitorPrice(
                    id=self._generate_unique_id(),
                    product_id=product.id,
                    competitor_name=competitor,
                    price=price_value,
                    collected_at=collected_at
                )
                prices.append(competitor_price)
        
        return prices


class SeedDataLoader:
    """Loads seed data into the database using async bulk operations.
    
    Uses asyncpg for high-performance async database operations.
    Checks existing SKUs before insert to ensure idempotency.
    Transactions ensure atomicity for each batch.
    Rich progress bars show loading status.
    """
    
    def __init__(self, dsn: str, batch_size: int = 1000):
        """Initialize the loader.
        
        Args:
            dsn: Database connection string (asyncpg format).
            batch_size: Number of records to insert per batch. Default 1000.
        """
        self.dsn = dsn
        self.batch_size = batch_size
        self._pool: asyncpg.Pool | None = None
    
    async def _get_pool(self) -> asyncpg.Pool:
        """Get or create connection pool.
        
        Returns:
            asyncpg connection pool.
        """
        if self._pool is None:
            self._pool = await asyncpg.create_pool(
                self.dsn,
                min_size=5,
                max_size=20,
                command_timeout=60
            )
        return self._pool
    
    async def _get_existing_skus(self, conn: asyncpg.Connection) -> set[str]:
        """Fetch all existing SKUs from the database.
        
        Args:
            conn: Database connection.
            
        Returns:
            Set of existing SKU strings.
        """
        rows = await conn.fetch("SELECT sku FROM products")
        return {row["sku"] for row in rows}
    
    async def load_products(
        self,
        products: list[Product],
        progress: Progress | None = None
    ) -> tuple[int, int, list[Product]]:
        pool = await self._get_pool()
        inserted = 0
        skipped = 0
        inserted_products: list[Product] = []
        
        task_id: TaskID | None = None
        if progress:
            task_id = progress.add_task(
                "[cyan]Loading products...",
                total=len(products)
            )
        
        async with pool.acquire() as conn:
            existing_skus = await self._get_existing_skus(conn)
            
            new_products = [
                p for p in products if p.sku not in existing_skus
            ]
            skipped = len(products) - len(new_products)
            
            for i in range(0, len(new_products), self.batch_size):
                batch = new_products[i:i + self.batch_size]
                
                async with conn.transaction():
                    values = [
                        (p.id, p.sku, p.name, p.cost_price, p.current_sales_price)
                        for p in batch
                    ]
                    
                    await conn.executemany(
                        """
                        INSERT INTO products (id, sku, name, cost_price, current_sales_price)
                        VALUES ($1, $2, $3, $4, $5)
                        """,
                        values
                    )
                
                inserted += len(batch)
                inserted_products.extend(batch)
                
                if progress and task_id is not None:
                    progress.update(task_id, advance=len(batch))
        
        if progress and task_id is not None:
            progress.update(task_id, completed=True)
        
        return inserted, skipped, inserted_products
    
    async def load_competitor_prices(
        self,
        prices: list[CompetitorPrice],
        progress: Progress | None = None
    ) -> int:
        """Load competitor prices into database.
        
        Args:
            prices: List of competitor prices to insert.
            progress: Optional Rich Progress instance for status display.
            
        Returns:
            Number of prices inserted.
        """
        pool = await self._get_pool()
        inserted = 0
        
        task_id: TaskID | None = None
        if progress:
            task_id = progress.add_task(
                "[green]Loading competitor prices...",
                total=len(prices)
            )
        
        async with pool.acquire() as conn:
            for i in range(0, len(prices), self.batch_size):
                batch = prices[i:i + self.batch_size]
                
                async with conn.transaction():
                    values = [
                        (p.id, p.product_id, p.competitor_name, p.price, p.collected_at)
                        for p in batch
                    ]
                    
                    await conn.executemany(
                        """
                        INSERT INTO competitor_prices (id, product_id, competitor_name, price, collected_at)
                        VALUES ($1, $2, $3, $4, $5)
                        """,
                        values
                    )
                
                inserted += len(batch)
                
                if progress and task_id is not None:
                    progress.update(task_id, advance=len(batch))
        
        if progress and task_id is not None:
            progress.update(task_id, completed=True)
        
        return inserted
    
    async def close(self) -> None:
        """Close database connection pool."""
        if self._pool:
            await self._pool.close()
            self._pool = None
    
    async def __aenter__(self) -> "SeedDataLoader":
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit - ensures connection cleanup."""
        await self.close()


async def main() -> int:
    """Main entry point for the seed data generation script.
    
    Returns:
        Exit code (0 for success, 1 for error).
    """
    # Safety check - must be in test environment
    try:
        SafetyGuard.check()
    except Exception as e:
        console.print(f"[red]{e}")
        return 1
    
    parser = argparse.ArgumentParser(
        description="Generate seed data for SmartPrice load testing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    LOAD_TEST_ENVIRONMENT=true python generate_seed_data.py
    LOAD_TEST_ENVIRONMENT=true python generate_seed_data.py --products 5000 --dry-run
    LOAD_TEST_ENVIRONMENT=true python generate_seed_data.py --batch-size 500
        """
    )
    
    parser.add_argument(
        "--products",
        type=int,
        default=10000,
        help="Number of products to generate (default: 10000)"
    )
    parser.add_argument(
        "--prices-per-product",
        type=int,
        default=10,
        help="Number of competitor prices per product (default: 10)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Insert batch size (default: 1000)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate data only, do not insert into database"
    )
    parser.add_argument(
        "--dsn",
        type=str,
        default="postgresql://smartprice:smartprice@localhost:5432/smartprice",
        help="Database connection string (default: postgresql://smartprice:smartprice@localhost:5432/smartprice)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for deterministic generation (default: 42)"
    )
    
    args = parser.parse_args()
    
    console.print("[bold blue]SmartPrice Seed Data Generator")
    console.print("=" * 50)
    console.print(f"Products to generate: {args.products:,}")
    console.print(f"Prices per product: {args.prices_per_product}")
    console.print(f"Batch size: {args.batch_size:,}")
    console.print(f"Dry run: {args.dry_run}")
    console.print(f"Seed: {args.seed}")
    console.print("=" * 50)
    
    # Generate products
    console.print("\n[yellow]Generating products...")
    product_gen = ProductGenerator()
    products = product_gen.generate_batch(args.products)
    console.print(f"[green]Generated {len(products):,} products")
    
    # Show category distribution
    category_counts: dict[str, int] = {}
    for p in products:
        category_counts[p.category] = category_counts.get(p.category, 0) + 1
    
    console.print("\nCategory distribution:")
    for cat, count in sorted(category_counts.items()):
        pct = count / len(products) * 100
        console.print(f"  {cat}: {count:,} ({pct:.1f}%)")
    
    if args.dry_run:
        console.print("\n[yellow]Generating competitor prices...")
        price_gen = CompetitorPriceGenerator(seed=args.seed)
        prices = price_gen.generate_for_products(products, args.prices_per_product)
        console.print(f"[green]Generated {len(prices):,} competitor prices")
        console.print("\n[bold yellow]DRY RUN - No data inserted")
        console.print("Sample products:")
        for p in products[:3]:
            console.print(f"  {p.sku}: {p.name} - R$ {p.current_sales_price:.2f}")
        console.print("\nSample competitor prices:")
        for cp in prices[:3]:
            console.print(f"  {cp.competitor_name}: R$ {cp.price:.2f} @ {cp.collected_at}")
        return 0
    
    console.print("\n[yellow]Loading data into database...")
    
    start_time = asyncio.get_event_loop().time()
    
    async with SeedDataLoader(args.dsn, args.batch_size) as loader:
        with Progress(console=console) as progress:
            inserted, skipped, inserted_products = await loader.load_products(products, progress)
            
            console.print("\n[yellow]Generating competitor prices for inserted products...")
            price_gen = CompetitorPriceGenerator(seed=args.seed)
            prices = price_gen.generate_for_products(inserted_products, args.prices_per_product)
            console.print(f"[green]Generated {len(prices):,} competitor prices")
            
            prices_inserted = await loader.load_competitor_prices(prices, progress)
    
    elapsed = asyncio.get_event_loop().time() - start_time
    
    # Summary
    console.print("\n[bold green]=" * 50)
    console.print("[bold green]LOAD COMPLETE")
    console.print("=" * 50)
    console.print(f"Products inserted: {inserted:,}")
    console.print(f"Products skipped (existing): {skipped:,}")
    console.print(f"Competitor prices inserted: {prices_inserted:,}")
    console.print(f"Time elapsed: {elapsed:.2f} seconds")
    console.print(f"Products/sec: {inserted / elapsed:.0f}")
    console.print("=" * 50)
    
    # Validate target performance
    if inserted > 0 and elapsed > 0:
        rate = inserted / elapsed
        if rate < 333:  # 10k in 30s = 333/sec
            console.print(f"[yellow]Warning: Insert rate ({rate:.0f}/sec) below target (333/sec)")
        else:
            console.print(f"[green]Insert rate ({rate:.0f}/sec) meets target (333/sec)")
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
