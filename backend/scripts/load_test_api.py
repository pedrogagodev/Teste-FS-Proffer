#!/usr/bin/env python3
"""HTTP API load testing script for SmartPrice ingest endpoint."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, cast

import aiohttp

from lib.calibration import CalibrationResult, LoadGeneratorCalibration
from lib.metrics import MetricsCollector
from lib.safety import SafetyGuard
from lib.validation import (
    BatchContractValidation,
    ConcurrencyValidation,
    SlidingWindowValidation,
    ValidationResult,
)


@dataclass
class ApiConfig:
    base_url: str
    api_key: str
    ingest_path: str
    request_timeout_sec: float = 10.0


@dataclass
class ScenarioRunResult:
    name: str
    passed: bool
    details: dict[str, Any]


def _utc_now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _build_price_item(sku: str, *, price: float, captured_at: str | None = None) -> dict[str, Any]:
    return {
        "sku": sku,
        "competitor": "load-test-competitor",
        "price": round(price, 2),
        "captured_at": captured_at or _utc_now_iso(),
    }


class LoadGenerator:
    """Async HTTP load generator with calibration and retry support."""

    def __init__(
        self,
        config: ApiConfig,
        metrics: MetricsCollector,
        *,
        max_connections: int = 2000,
    ) -> None:
        self._config = config
        self._metrics = metrics
        self._max_connections = max_connections
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> "LoadGenerator":
        timeout = aiohttp.ClientTimeout(total=self._config.request_timeout_sec)
        connector = aiohttp.TCPConnector(
            limit=self._max_connections,
            limit_per_host=self._max_connections,
            ttl_dns_cache=300,
            keepalive_timeout=60,
            enable_cleanup_closed=True,
        )
        self._session = aiohttp.ClientSession(
            timeout=timeout,
            connector=connector,
            headers={
                "X-API-Key": self._config.api_key,
                "Content-Type": "application/json",
                "Connection": "keep-alive",
            },
        )
        self._metrics.start()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._session is not None:
            await self._session.close()

    async def post_json(
        self,
        path: str,
        payload: dict[str, Any],
        *,
        max_503_retries: int = 3,
        backoff_base_sec: float = 0.1,
    ) -> tuple[int, dict[str, Any], float, str | None]:
        if self._session is None:
            raise RuntimeError("LoadGenerator session not initialized")

        url = f"{self._config.base_url.rstrip('/')}/{path.lstrip('/')}"
        attempt = 0

        while True:
            started = time.perf_counter()
            try:
                async with self._session.post(url, json=payload) as response:
                    latency_ms = (time.perf_counter() - started) * 1000
                    text = await response.text()
                    try:
                        body = json.loads(text) if text else {}
                    except json.JSONDecodeError:
                        body = {"raw_response": text}

                    error = None
                    if response.status >= 400:
                        error = body.get("detail") if isinstance(body, dict) else f"HTTP {response.status}"

                    self._metrics.record_request(
                        latency_ms=latency_ms,
                        status_code=response.status,
                        error=error,
                    )

                    if response.status == 503 and attempt < max_503_retries:
                        backoff = backoff_base_sec * (2**attempt)
                        jitter = random.uniform(0.0, backoff * 0.2)
                        await asyncio.sleep(backoff + jitter)
                        attempt += 1
                        continue

                    return response.status, body, latency_ms, error

            except asyncio.TimeoutError:
                latency_ms = (time.perf_counter() - started) * 1000
                error = "request timeout"
                self._metrics.record_request(latency_ms=latency_ms, status_code=408, error=error)
                return 408, {"detail": error}, latency_ms, error
            except aiohttp.ClientError as exc:
                latency_ms = (time.perf_counter() - started) * 1000
                error = str(exc)
                self._metrics.record_request(latency_ms=latency_ms, status_code=503, error=error)
                if attempt < max_503_retries:
                    backoff = backoff_base_sec * (2**attempt)
                    jitter = random.uniform(0.0, backoff * 0.2)
                    await asyncio.sleep(backoff + jitter)
                    attempt += 1
                    continue
                return 503, {"detail": error}, latency_ms, error

    async def calibrate(
        self,
        *,
        target_rps: int,
        path: str,
        payload_factory: Callable[[], dict[str, Any]],
    ) -> CalibrationResult:
        async def calibration_test() -> bool:
            status, _, _, _ = await self.post_json(path, payload_factory())
            return 200 <= status < 300

        calibrator = LoadGeneratorCalibration(
            target_rps=float(target_rps),
            test_fn=calibration_test,
            max_concurrency=max(50, min(3000, target_rps * 2)),
            warmup_duration=5.0,
            validation_duration=10.0,
            ceiling_test_max_duration=20.0,
            max_error_rate=0.05,
        )
        return await calibrator.calibrate()

    async def run_rps_test(
        self,
        *,
        path: str,
        target_rps: int,
        duration_sec: int,
        payload_factory: Callable[[], dict[str, Any]],
        concurrency: int,
    ) -> dict[str, Any]:
        self._metrics.reset()
        self._metrics.start()
        start = time.monotonic()
        next_tick = start
        sent = 0
        semaphore = asyncio.Semaphore(max(1, concurrency))
        tasks: set[asyncio.Task[None]] = set()

        async def issue_request() -> None:
            async with semaphore:
                await self.post_json(path, payload_factory())

        interval = 1.0 / target_rps if target_rps > 0 else 0.0

        while (time.monotonic() - start) < duration_sec:
            now = time.monotonic()
            if interval > 0 and now < next_tick:
                await asyncio.sleep(next_tick - now)

            task = asyncio.create_task(issue_request())
            tasks.add(task)
            task.add_done_callback(tasks.discard)
            sent += 1

            if interval > 0:
                next_tick += interval

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        summary = self._metrics.get_summary()
        return {
            "requests_scheduled": sent,
            "metrics": asdict(summary),
        }


class BatchContractValidator:
    """Validates API batch boundaries with live requests."""

    BOUNDARY_CASES = (0, 1, 500, 501)

    def __init__(self) -> None:
        self._validator = BatchContractValidation()

    async def run(self, generator: LoadGenerator, ingest_path: str) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        all_passed = True

        for count in self.BOUNDARY_CASES:
            payload = {
                "prices": [
                    _build_price_item(f"BATCH-{count}-{idx}", price=10.0 + idx)
                    for idx in range(count)
                ]
            }
            status, body, _, _ = await generator.post_json(ingest_path, payload)
            validation = self._validator.validate_batch_response(
                item_count=count,
                actual_status=status,
                response_body=body,
            )
            all_passed = all_passed and validation.passed
            results.append(
                {
                    "item_count": count,
                    "http_status": status,
                    "passed": validation.passed,
                    "message": validation.message,
                    "details": validation.details,
                }
            )

        return {
            "passed": all_passed,
            "contract": self._validator.get_contract_summary(),
            "results": results,
        }


class SustainedThroughputScenario:
    TARGET_RPS = 578
    DURATION_SEC = 300
    MAX_ERROR_PCT = 1.0
    LATENCY_P95_MS = 500

    @classmethod
    async def run(
        cls,
        generator: LoadGenerator,
        ingest_path: str,
        *,
        target_rps: int | None = None,
        duration_sec: int | None = None,
    ) -> ScenarioRunResult:
        requested_rps = target_rps or cls.TARGET_RPS
        requested_duration = duration_sec or cls.DURATION_SEC

        calibration = await generator.calibrate(
            target_rps=requested_rps,
            path=ingest_path,
            payload_factory=lambda: {"prices": [_build_price_item("CAL-SUSTAINED", price=9.99)]},
        )

        concurrency = max(1, calibration.recommended_concurrency or int(requested_rps * 0.2))
        run_result = await generator.run_rps_test(
            path=ingest_path,
            target_rps=requested_rps,
            duration_sec=requested_duration,
            payload_factory=lambda: {
                "prices": [_build_price_item(f"SUSTAINED-{random.randint(1, 1000000)}", price=12.34)]
            },
            concurrency=concurrency,
        )

        metrics = run_result["metrics"]
        error_pct = (metrics["failed_requests"] / max(1, metrics["total_requests"])) * 100.0
        achieved_rps = metrics["rps"]
        min_rps = requested_rps * 0.95
        passed = (
            error_pct <= cls.MAX_ERROR_PCT
            and metrics["p95_latency_ms"] <= cls.LATENCY_P95_MS
            and achieved_rps >= min_rps
        )

        details = {
            "target_rps": requested_rps,
            "duration_sec": requested_duration,
            "error_pct": error_pct,
            "max_error_pct": cls.MAX_ERROR_PCT,
            "p95_latency_ms": metrics["p95_latency_ms"],
            "p95_limit_ms": cls.LATENCY_P95_MS,
            "achieved_rps": achieved_rps,
            "min_rps": min_rps,
            "calibration": asdict(calibration),
            "run": run_result,
        }
        return ScenarioRunResult(name="sustained", passed=passed, details=details)


class BurstScenario:
    TARGET_RPS = 2000
    DURATION_SEC = 30
    MAX_ERROR_PCT = 5.0

    @classmethod
    async def run(
        cls,
        generator: LoadGenerator,
        ingest_path: str,
        *,
        target_rps: int | None = None,
        duration_sec: int | None = None,
    ) -> ScenarioRunResult:
        requested_rps = target_rps or cls.TARGET_RPS
        requested_duration = duration_sec or cls.DURATION_SEC

        calibration = await generator.calibrate(
            target_rps=requested_rps,
            path=ingest_path,
            payload_factory=lambda: {"prices": [_build_price_item("CAL-BURST", price=8.88)]},
        )

        concurrency = max(1, calibration.recommended_concurrency or int(requested_rps * 0.15))
        run_result = await generator.run_rps_test(
            path=ingest_path,
            target_rps=requested_rps,
            duration_sec=requested_duration,
            payload_factory=lambda: {
                "prices": [_build_price_item(f"BURST-{random.randint(1, 1000000)}", price=13.21)]
            },
            concurrency=concurrency,
        )

        metrics = run_result["metrics"]
        error_pct = (metrics["failed_requests"] / max(1, metrics["total_requests"])) * 100.0
        achieved_rps = metrics["rps"]
        min_rps = requested_rps * 0.90
        passed = error_pct <= cls.MAX_ERROR_PCT and achieved_rps >= min_rps

        details = {
            "target_rps": requested_rps,
            "duration_sec": requested_duration,
            "error_pct": error_pct,
            "max_error_pct": cls.MAX_ERROR_PCT,
            "achieved_rps": achieved_rps,
            "min_rps": min_rps,
            "calibration": asdict(calibration),
            "run": run_result,
        }
        return ScenarioRunResult(name="burst", passed=passed, details=details)


class SlidingWindowScenario:
    """Validates 24h sliding window behavior."""

    @classmethod
    async def run(cls, generator: LoadGenerator, ingest_path: str) -> ScenarioRunResult:
        reference_time = datetime.utcnow()
        older_than_24h = reference_time - timedelta(hours=24, minutes=1)
        within_24h = reference_time - timedelta(hours=1)

        validator = SlidingWindowValidation(reference_time=reference_time)
        old_result = validator.validate_price_timestamp(older_than_24h)
        fresh_result = validator.validate_price_timestamp(within_24h)

        payload = {
            "prices": [
                _build_price_item(
                    "SLIDING-SKU",
                    price=50.0,
                    captured_at=older_than_24h.replace(microsecond=0).isoformat() + "Z",
                ),
                _build_price_item(
                    "SLIDING-SKU",
                    price=100.0,
                    captured_at=within_24h.replace(microsecond=0).isoformat() + "Z",
                ),
            ]
        }
        status, body, _, error = await generator.post_json(ingest_path, payload)

        included_validation = ValidationResult(
            passed=fresh_result.passed,
            message="Price within 24h included in calculation window",
            details=fresh_result.details,
        )
        excluded_validation = ValidationResult(
            passed=not old_result.passed,
            message="Price older than 24h excluded from calculation window",
            details=old_result.details,
        )

        passed = (
            200 <= status < 300
            and included_validation.passed
            and excluded_validation.passed
        )

        details = {
            "http_status": status,
            "http_error": error,
            "response": body,
            "excluded_old_price_validation": asdict(excluded_validation),
            "included_fresh_price_validation": asdict(included_validation),
        }
        return ScenarioRunResult(name="sliding", passed=passed, details=details)


class ConcurrencyScenario:
    CONCURRENT_USERS = 50

    @classmethod
    async def run(cls, generator: LoadGenerator, ingest_path: str) -> ScenarioRunResult:
        validator = ConcurrencyValidation()
        sku = "CONCURRENCY-SKU"

        operations = [
            {
                "operation_id": f"op-{idx}",
                "payload": {
                    "prices": [_build_price_item(sku, price=20.0 + idx * 0.01)],
                    "request_id": f"req-{idx}",
                },
            }
            for idx in range(cls.CONCURRENT_USERS)
        ]

        duplicate_checks = [validator.check_duplicate(op["operation_id"]) for op in operations]

        responses = await asyncio.gather(
            *[
                generator.post_json(ingest_path, op["payload"])
                for op in operations
            ],
            return_exceptions=True,
        )

        accepted = 0
        failed = 0
        failures: list[str] = []
        for idx, response in enumerate(responses):
            if not isinstance(response, tuple):
                failed += 1
                failures.append(f"operation {idx}: {response}")
                continue

            status, _, _, error = cast(
                tuple[int, dict[str, Any], float, str | None],
                response,
            )
            if 200 <= status < 300:
                accepted += 1
            else:
                failed += 1
                failures.append(f"operation {idx}: status={status}, error={error}")

        race_check = validator.validate_race_condition_scenario(
            concurrent_requests=[{"request_id": op["payload"]["request_id"]} for op in operations],
            final_state={
                "sku": sku,
                "update_count": accepted,
                "expected_price": None,
                "actual_price": None,
            },
        )
        duplicate_rate = validator.validate_duplicate_rate()

        all_duplicate_checks = all(check.passed for check in duplicate_checks)
        passed = all_duplicate_checks and race_check.passed and duplicate_rate.passed and failed == 0

        details = {
            "concurrent_users": cls.CONCURRENT_USERS,
            "accepted": accepted,
            "failed": failed,
            "failures": failures,
            "duplicate_checks": [asdict(result) for result in duplicate_checks],
            "race_condition_validation": asdict(race_check),
            "duplicate_rate_validation": asdict(duplicate_rate),
        }
        return ScenarioRunResult(name="concurrency", passed=passed, details=details)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SmartPrice API load testing")
    parser.add_argument(
        "--scenario",
        required=True,
        choices=["sustained", "burst", "sliding", "concurrency"],
        help="Scenario to execute",
    )
    parser.add_argument("--rps", type=int, default=None, help="Target requests per second")
    parser.add_argument("--duration", type=int, default=None, help="Test duration in seconds")
    parser.add_argument("--base-url", required=True, help="Base URL for API")
    parser.add_argument("--api-key", required=True, help="API key for authentication")
    parser.add_argument("--output", default="load_test_results.json", help="Output JSON path")
    parser.add_argument(
        "--ingest-path",
        default="/prices/ingest",
        help="Relative ingest endpoint path",
    )
    return parser.parse_args()


async def run_selected_scenario(args: argparse.Namespace) -> dict[str, Any]:
    metrics = MetricsCollector()
    config = ApiConfig(
        base_url=args.base_url,
        api_key=args.api_key,
        ingest_path=args.ingest_path,
    )

    async with LoadGenerator(config=config, metrics=metrics) as generator:
        batch_validator = BatchContractValidator()
        batch_results = await batch_validator.run(generator, config.ingest_path)

        if args.scenario == "sustained":
            scenario = await SustainedThroughputScenario.run(
                generator,
                config.ingest_path,
                target_rps=args.rps,
                duration_sec=args.duration,
            )
        elif args.scenario == "burst":
            scenario = await BurstScenario.run(
                generator,
                config.ingest_path,
                target_rps=args.rps,
                duration_sec=args.duration,
            )
        elif args.scenario == "sliding":
            scenario = await SlidingWindowScenario.run(generator, config.ingest_path)
        else:
            scenario = await ConcurrencyScenario.run(generator, config.ingest_path)

        final_metrics = asdict(metrics.get_summary())

    return {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "scenario": asdict(scenario),
        "batch_contract": batch_results,
        "metrics": final_metrics,
    }


def main() -> None:
    SafetyGuard.check()
    args = parse_args()

    try:
        results = asyncio.run(run_selected_scenario(args))
    except Exception as exc:
        failure = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "scenario": args.scenario,
            "passed": False,
            "error": str(exc),
        }
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(failure, f, indent=2)
        raise

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    scenario_passed = results["scenario"]["passed"]
    batch_passed = results["batch_contract"]["passed"]
    overall = scenario_passed and batch_passed
    print(f"Scenario: {results['scenario']['name']} | Scenario passed: {scenario_passed}")
    print(f"Batch contract passed: {batch_passed}")
    print(f"Overall passed: {overall}")
    print(f"Results written to: {args.output}")


if __name__ == "__main__":
    main()
