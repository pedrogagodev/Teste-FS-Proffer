"""Load Generator Calibration Module.

Provides calibration capabilities for load generators before running actual tests.
Performs warm-up, ceiling test, and validation phases to determine optimal concurrency.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeAlias


@dataclass
class CalibrationResult:
    max_rps: float
    recommended_concurrency: int
    passed: bool
    actual_rps: float = 0.0
    error_rate: float = 0.0
    message: str = ""


test_request: TypeAlias = Callable[[], Awaitable[bool]]


class LoadGeneratorCalibration:
    def __init__(
        self,
        target_rps: float,
        test_fn: Callable[[], Awaitable[bool]],
        max_concurrency: int = 1000,
        min_success_rate: float = 0.99,
        warmup_duration: float = 10.0,
        warmup_rps_percent: float = 0.1,
        ceiling_test_max_duration: float = 30.0,
        validation_duration: float = 30.0,
        max_error_rate: float = 0.01,
    ) -> None:
        self.target_rps = target_rps
        self.test_fn = test_fn
        self.max_concurrency = max_concurrency
        self.min_success_rate = min_success_rate
        self.warmup_duration = warmup_duration
        self.warmup_rps_percent = warmup_rps_percent
        self.ceiling_test_max_duration = ceiling_test_max_duration
        self.validation_duration = validation_duration
        self.max_error_rate = max_error_rate

        self._abort_requested = False
        self._results: dict[int, dict[str, float]] = {}

    async def calibrate(self) -> CalibrationResult:
        print(f"[Calibration] Starting calibration for target {self.target_rps} RPS")

        await self._warmup()

        if self._abort_requested:
            return CalibrationResult(
                max_rps=0.0,
                recommended_concurrency=0,
                passed=False,
                message="Calibration aborted during warm-up"
            )

        max_rps, ceiling_concurrency = await self._ceiling_test()

        if self._abort_requested:
            return CalibrationResult(
                max_rps=max_rps,
                recommended_concurrency=0,
                passed=False,
                message="Calibration aborted during ceiling test"
            )

        print(f"[Calibration] Ceiling found: {max_rps:.1f} RPS at concurrency {ceiling_concurrency}")

        if max_rps < self.target_rps:
            return CalibrationResult(
                max_rps=max_rps,
                recommended_concurrency=0,
                passed=False,
                message=f"Generator cannot meet target. Max: {max_rps:.1f} RPS, Target: {self.target_rps} RPS"
            )

        recommended = self._find_concurrency_for_target()

        validation_passed, actual_rps, error_rate = await self._validation(recommended)

        if not validation_passed:
            return CalibrationResult(
                max_rps=max_rps,
                recommended_concurrency=recommended,
                passed=False,
                actual_rps=actual_rps,
                error_rate=error_rate,
                message=f"Validation failed. Error rate: {error_rate:.2%}, RPS: {actual_rps:.1f}"
            )

        return CalibrationResult(
            max_rps=max_rps,
            recommended_concurrency=recommended,
            passed=True,
            actual_rps=actual_rps,
            error_rate=error_rate,
            message=f"Calibration successful. Use concurrency={recommended} for {self.target_rps} RPS"
        )

    def abort(self) -> None:
        self._abort_requested = True

    async def _warmup(self) -> None:
        warmup_rps = self.target_rps * self.warmup_rps_percent
        warmup_concurrency = max(1, int(warmup_rps * 0.1))

        print(f"[Calibration] Warm-up: {warmup_rps:.1f} RPS for {self.warmup_duration}s")

        await self._run_load(
            concurrency=warmup_concurrency,
            target_rps=warmup_rps,
            duration=self.warmup_duration
        )

    async def _ceiling_test(self) -> tuple[float, int]:
        print(f"[Calibration] Ceiling test (max {self.ceiling_test_max_duration}s)")

        low, high = 1, self.max_concurrency
        best_result: tuple[float, int] = (0.0, 1)

        start_time = time.monotonic()

        while low <= high and not self._abort_requested:
            if time.monotonic() - start_time > self.ceiling_test_max_duration:
                print("[Calibration] Ceiling test timeout")
                break

            mid = (low + high) // 2

            rps, success_rate = await self._run_load(
                concurrency=mid,
                target_rps=float('inf'),
                duration=5.0
            )

            self._results[mid] = {'rps': rps, 'success_rate': success_rate}

            if success_rate >= self.min_success_rate:
                if rps > best_result[0]:
                    best_result = (rps, mid)
                low = mid + 1
            else:
                high = mid - 1

        return best_result

    async def _validation(self, concurrency: int) -> tuple[bool, float, float]:
        print(f"[Calibration] Validation: {concurrency} concurrency for {self.validation_duration}s")

        rps, success_rate = await self._run_load(
            concurrency=concurrency,
            target_rps=self.target_rps,
            duration=self.validation_duration
        )

        error_rate = 1.0 - success_rate
        passed = error_rate <= self.max_error_rate and rps >= self.target_rps * 0.95

        print(f"[Calibration] Validation result: {rps:.1f} RPS, {error_rate:.2%} errors")

        return passed, rps, error_rate

    async def _run_load(
        self,
        concurrency: int,
        target_rps: float,
        duration: float
    ) -> tuple[float, float]:
        results: list[bool] = []
        start_time = time.monotonic()

        if target_rps == float('inf'):
            delay = 0.0
        else:
            delay = concurrency / target_rps if target_rps > 0 else 0.0

        async def worker() -> None:
            while time.monotonic() - start_time < duration and not self._abort_requested:
                try:
                    success = await self.test_fn()
                    results.append(success)
                except Exception:
                    results.append(False)

                if delay > 0:
                    await asyncio.sleep(delay)

        workers = [asyncio.create_task(worker()) for _ in range(concurrency)]

        await asyncio.sleep(duration)

        for w in workers:
            w.cancel()

        await asyncio.gather(*workers, return_exceptions=True)

        elapsed = time.monotonic() - start_time
        total = len(results)
        successes = sum(results) if results else 0

        rps = total / elapsed if elapsed > 0 else 0.0
        success_rate = successes / total if total > 0 else 0.0

        return rps, success_rate

    def _find_concurrency_for_target(self) -> int:
        if not self._results:
            return 1

        sorted_results = sorted(self._results.items())

        for concurrency, metrics in sorted_results:
            if metrics['rps'] >= self.target_rps:
                return concurrency

        max_tested = max(self._results.keys())
        max_rps = self._results[max_tested]['rps']

        if max_rps > 0:
            extrapolated = int(self.target_rps / max_rps * max_tested * 1.1)
            return min(extrapolated, self.max_concurrency)

        return self.max_concurrency


async def quick_calibration(
    target_rps: float,
    test_fn: Callable[[], Awaitable[bool]],
    **kwargs
) -> CalibrationResult:
    calibrator = LoadGeneratorCalibration(
        target_rps=target_rps,
        test_fn=test_fn,
        **kwargs
    )
    return await calibrator.calibrate()
