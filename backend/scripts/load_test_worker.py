#!/usr/bin/env python3
"""Worker Load Testing Script for SmartPrice.

Publishes messages to Redis Streams and monitors worker processing throughput.
Validates data integrity after processing completes.

Usage:
    LOAD_TEST_ENVIRONMENT=true python load_test_worker.py --messages 100000
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

import asyncpg
import redis.asyncio as redis
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TaskID, TextColumn

from lib.safety import SafetyGuard

console = Console()


@dataclass
class ProcessingResult:
    """Result of worker processing monitoring."""
    success: bool
    processed_count: int
    processing_time_sec: float
    avg_rate: float
    errors: list[str] = field(default_factory=list)


@dataclass
class PublishResult:
    """Result of message publishing."""
    published_count: int
    publish_time_sec: float
    avg_rate: float


class RedisStreamPublisher:
    """Publishes messages to Redis Streams for testing."""
    
    def __init__(self, redis_client: redis.Redis, stream: str = "ingestion-events"):
        self.redis = redis_client
        self.stream = stream
    
    async def publish_batch(
        self,
        messages: list[dict],
        stream: str | None = None
    ) -> int:
        """Publish a batch of messages to Redis Stream.
        
        Args:
            messages: List of message dictionaries
            stream: Stream name (defaults to constructor value)
            
        Returns:
            Number of messages published
        """
        target_stream = stream or self.stream
        
        pipe = self.redis.pipeline()
        for msg in messages:
            pipe.xadd(target_stream, {"data": json.dumps(msg)})
        
        await pipe.execute()
        return len(messages)
    
    async def publish_volume(
        self,
        count: int,
        batch_size: int = 100,
        progress_task: TaskID | None = None,
        progress: Progress | None = None
    ) -> PublishResult:
        """Publish a large volume of messages with progress tracking.
        
        Args:
            count: Total number of messages to publish
            batch_size: Number of messages per batch
            progress_task: Optional Rich progress task ID
            progress: Optional Rich Progress instance
            
        Returns:
            PublishResult with statistics
        """
        start_time = time.monotonic()
        published = 0
        
        # Generate sample price data
        skus = [f"MED-{i:05d}" for i in range(1, 1001)]
        competitors = ["Drogasil", "Raia", "Pague Menos", "Ultrafarma", 
                      "Farmácia Popular", "Droga Raia", "São João"]
        
        batch = []
        for i in range(count):
            msg = {
                "sku": random.choice(skus),
                "competitor": random.choice(competitors),
                "price": round(random.uniform(5.0, 500.0), 2),
                "captured_at": datetime.utcnow().isoformat()
            }
            batch.append(msg)
            
            if len(batch) >= batch_size:
                await self.publish_batch(batch)
                published += len(batch)
                batch = []
                
                if progress and progress_task:
                    progress.update(progress_task, completed=published)
        
        # Publish remaining messages
        if batch:
            await self.publish_batch(batch)
            published += len(batch)
            if progress and progress_task:
                progress.update(progress_task, completed=published)
        
        elapsed = time.monotonic() - start_time
        avg_rate = published / elapsed if elapsed > 0 else 0
        
        return PublishResult(
            published_count=published,
            publish_time_sec=elapsed,
            avg_rate=avg_rate
        )


class WorkerMonitor:
    """Monitors worker processing via Redis."""
    
    def __init__(
        self,
        redis_client: redis.Redis,
        stream: str = "ingestion-events",
        group: str = "smartprice-consumers",
        dlq_stream: str = "ingestion-events-dlq"
    ):
        self.redis = redis_client
        self.stream = stream
        self.group = group
        self.dlq_stream = dlq_stream
    
    async def get_pending_count(self) -> int:
        """Get XPENDING count for the consumer group."""
        try:
            pending = await self.redis.xpending(self.stream, self.group)
            return pending["pending"] if isinstance(pending, dict) else 0
        except Exception:
            return 0
    
    async def get_stream_length(self) -> int:
        """Get XLEN stream length."""
        return await self.redis.xlen(self.stream)
    
    async def get_dlq_length(self) -> int:
        """Get DLQ stream length."""
        return await self.redis.xlen(self.dlq_stream)
    
    async def get_memory_usage(self) -> dict[str, Any]:
        """Get Redis memory usage statistics."""
        info = await self.redis.info("memory")
        return {
            "used_memory": info.get("used_memory", 0),
            "used_memory_human": info.get("used_memory_human", "0B"),
            "peak_memory": info.get("used_memory_peak", 0),
        }
    
    async def wait_for_processing(
        self,
        expected_count: int,
        timeout_sec: int = 300,
        poll_interval: float = 5.0,
        progress_task: TaskID | None = None,
        progress: Progress | None = None
    ) -> ProcessingResult:
        """Wait for all messages to be processed.
        
        Args:
            expected_count: Expected number of messages to process
            timeout_sec: Maximum time to wait
            poll_interval: Seconds between polls
            progress_task: Optional Rich progress task ID
            progress: Optional Rich Progress instance
            
        Returns:
            ProcessingResult with statistics
        """
        start_time = time.monotonic()
        last_pending = expected_count
        last_change_time = start_time
        processed_so_far = 0
        errors = []
        
        console.print(f"[cyan]Monitoring processing: {expected_count} messages...[/cyan]")
        
        while True:
            elapsed = time.monotonic() - start_time
            
            if elapsed > timeout_sec:
                errors.append(f"Timeout after {timeout_sec}s")
                break
            
            pending = await self.get_pending_count()
            processed_so_far = expected_count - pending
            
            if progress and progress_task:
                progress.update(progress_task, completed=processed_so_far)
            
            # Check for progress
            if pending < last_pending:
                last_pending = pending
                last_change_time = time.monotonic()
                console.print(
                    f"[green]Progress: {processed_so_far}/{expected_count} "
                    f"({processed_so_far/expected_count*100:.1f}%) - "
                    f"Rate: {processed_so_far/elapsed:.1f} msg/s[/green]"
                )
            
            # Check for stuck processing
            if time.monotonic() - last_change_time > 60:
                errors.append("Processing appears stuck (no progress for 60s)")
                break
            
            # Check completion
            if pending == 0:
                console.print(f"[green]All {expected_count} messages processed![/green]")
                break
            
            await asyncio.sleep(poll_interval)
        
        total_time = time.monotonic() - start_time
        final_processed = expected_count - await self.get_pending_count()
        avg_rate = final_processed / total_time if total_time > 0 else 0
        
        return ProcessingResult(
            success=len(errors) == 0 and final_processed >= expected_count * 0.99,
            processed_count=final_processed,
            processing_time_sec=total_time,
            avg_rate=avg_rate,
            errors=errors
        )


class DataIntegrityValidator:
    """Validates data integrity after worker processing."""
    
    def __init__(self, dsn: str):
        self.dsn = dsn
    
    async def validate_price_count(
        self,
        expected_min: int,
        collected_after: datetime | None = None
    ) -> dict[str, Any]:
        """Validate competitor_prices count matches expected.
        
        Args:
            expected_min: Minimum expected count
            collected_after: Only count prices collected after this time
            
        Returns:
            Validation result dictionary
        """
        conn = await asyncpg.connect(self.dsn)
        try:
            if collected_after:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM competitor_prices WHERE collected_at > $1",
                    collected_after
                )
            else:
                count = await conn.fetchval("SELECT COUNT(*) FROM competitor_prices")
            
            return {
                "valid": count >= expected_min,
                "expected_min": expected_min,
                "actual": count,
                "message": f"Competitor prices: {count} (expected >= {expected_min})"
            }
        finally:
            await conn.close()
    
    async def validate_suggestions_created(
        self,
        expected_min: int = 1
    ) -> dict[str, Any]:
        """Validate that price suggestions were generated.
        
        Args:
            expected_min: Minimum expected suggestions
            
        Returns:
            Validation result dictionary
        """
        conn = await asyncpg.connect(self.dsn)
        try:
            count = await conn.fetchval("SELECT COUNT(*) FROM price_suggestions")
            
            return {
                "valid": count >= expected_min,
                "expected_min": expected_min,
                "actual": count,
                "message": f"Price suggestions: {count} (expected >= {expected_min})"
            }
        finally:
            await conn.close()
    
    async def check_duplicates(self) -> dict[str, Any]:
        """Check for duplicate prices in the database.
        
        Returns:
            Validation result dictionary
        """
        conn = await asyncpg.connect(self.dsn)
        try:
            # Check for duplicates: same product, competitor, and collected_at
            duplicates = await conn.fetch(
                """
                SELECT product_id, competitor_name, collected_at, COUNT(*) as cnt
                FROM competitor_prices
                GROUP BY product_id, competitor_name, collected_at
                HAVING COUNT(*) > 1
                LIMIT 10
                """
            )
            
            dup_count = len(duplicates)
            return {
                "valid": dup_count == 0,
                "duplicate_count": dup_count,
                "message": f"Duplicate prices found: {dup_count}" if dup_count > 0 else "No duplicates found"
            }
        finally:
            await conn.close()
    
    async def get_dlq_status(self, max_entries: int = 10) -> dict[str, Any]:
        """Get DLQ (Dead Letter Queue) status.
        
        Args:
            max_entries: Maximum number of DLQ entries to inspect
            
        Returns:
            DLQ status dictionary
        """
        # This would need Redis connection - simplified version
        return {
            "valid": True,
            "dlq_entries": 0,
            "message": "DLQ check requires Redis connection"
        }


async def main():
    parser = argparse.ArgumentParser(
        description="Load test SmartPrice worker processing"
    )
    parser.add_argument(
        "--messages",
        type=int,
        default=100000,
        help="Number of messages to publish (default: 100000)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Publish batch size (default: 100)"
    )
    parser.add_argument(
        "--monitor-timeout",
        type=int,
        default=300,
        help="Max seconds to wait for processing (default: 300)"
    )
    parser.add_argument(
        "--validate-integrity",
        action="store_true",
        help="Enable data integrity validation"
    )
    parser.add_argument(
        "--redis-url",
        default="redis://localhost:6379",
        help="Redis URL (default: redis://localhost:6379)"
    )
    parser.add_argument(
        "--dsn",
        default="postgresql://smartprice:smartprice@localhost:5432/smartprice",
        help="PostgreSQL connection string"
    )
    parser.add_argument(
        "--stream",
        default="ingestion-events",
        help="Redis stream name (default: ingestion-events)"
    )
    parser.add_argument(
        "--output",
        default="results/worker.json",
        help="Output file for results (default: results/worker.json)"
    )
    
    args = parser.parse_args()
    
    # Safety check
    SafetyGuard.check()
    
    console.print("[bold blue]SmartPrice Worker Load Test[/bold blue]")
    console.print(f"Messages: {args.messages:,}")
    console.print(f"Redis: {args.redis_url}")
    console.print()
    
    # Connect to Redis
    redis_client = redis.from_url(args.redis_url)
    
    try:
        # Test connection
        await redis_client.ping()
        console.print("[green]Redis connection: OK[/green]")
        
        publisher = RedisStreamPublisher(redis_client, args.stream)
        monitor = WorkerMonitor(redis_client, args.stream)
        
        # Phase 1: Publish messages
        console.print(f"\n[bold]Phase 1: Publishing {args.messages:,} messages...[/bold]")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            publish_task = progress.add_task(
                f"Publishing {args.messages:,} messages...",
                total=args.messages
            )
            
            publish_result = await publisher.publish_volume(
                count=args.messages,
                batch_size=args.batch_size,
                progress_task=publish_task,
                progress=progress
            )
        
        console.print(f"[green]Published {publish_result.published_count:,} messages[/green]")
        console.print(f"Time: {publish_result.publish_time_sec:.1f}s")
        console.print(f"Rate: {publish_result.avg_rate:.1f} msg/s")
        
        # Phase 2: Monitor processing
        console.print(f"\n[bold]Phase 2: Monitoring processing...[/bold]")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            monitor_task = progress.add_task(
                f"Processing {args.messages:,} messages...",
                total=args.messages
            )
            
            processing_result = await monitor.wait_for_processing(
                expected_count=args.messages,
                timeout_sec=args.monitor_timeout,
                progress_task=monitor_task,
                progress=progress
            )
        
        console.print(f"\n[bold]Processing Results:[/bold]")
        console.print(f"Processed: {processing_result.processed_count:,}/{args.messages:,}")
        console.print(f"Time: {processing_result.processing_time_sec:.1f}s")
        console.print(f"Rate: {processing_result.avg_rate:.1f} msg/s")
        
        if processing_result.errors:
            console.print(f"[yellow]Warnings: {', '.join(processing_result.errors)}[/yellow]")
        
        # Phase 3: Data integrity validation (optional)
        integrity_results = {}
        if args.validate_integrity:
            console.print(f"\n[bold]Phase 3: Validating data integrity...[/bold]")
            
            validator = DataIntegrityValidator(args.dsn)
            
            # Validate price count
            price_validation = await validator.validate_price_count(
                expected_min=int(args.messages * 0.95)  # Allow 5% loss
            )
            integrity_results["price_count"] = price_validation
            console.print(f"  {price_validation['message']}")
            
            # Validate suggestions
            suggestions_validation = await validator.validate_suggestions_created()
            integrity_results["suggestions"] = suggestions_validation
            console.print(f"  {suggestions_validation['message']}")
            
            # Check duplicates
            dup_validation = await validator.check_duplicates()
            integrity_results["duplicates"] = dup_validation
            console.print(f"  {dup_validation['message']}")
            
            # Get DLQ status
            dlq_status = await monitor.get_dlq_length()
            integrity_results["dlq"] = {"entries": dlq_status}
            console.print(f"  DLQ entries: {dlq_status}")
        
        # Save results
        results = {
            "timestamp": datetime.utcnow().isoformat(),
            "configuration": {
                "messages": args.messages,
                "batch_size": args.batch_size,
                "redis_url": args.redis_url,
                "stream": args.stream
            },
            "publishing": asdict(publish_result),
            "processing": asdict(processing_result),
            "integrity": integrity_results,
            "success": processing_result.success and publish_result.published_count == args.messages
        }
        
        import os
        os.makedirs(os.path.dirname(args.output), exist_ok=True)
        
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2)
        
        console.print(f"\n[green]Results saved to: {args.output}[/green]")
        
        # Final status
        if results["success"]:
            console.print("\n[bold green]✓ Load test PASSED[/bold green]")
            return 0
        else:
            console.print("\n[bold red]✗ Load test FAILED[/bold red]")
            return 1
            
    finally:
        await redis_client.close()


if __name__ == "__main__":
    import random
    exit(asyncio.run(main()))
