"""
Validation module for load test scenarios.

This module provides validation classes for testing the SmartPrice pharmaceutical
pricing engine under various load conditions including sliding window behavior,
concurrency scenarios, and batch contract constraints.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, List, Optional, Protocol
from enum import Enum


@dataclass
class ValidationResult:
    """Result of a validation check.
    
    Attributes:
        passed: Whether the validation passed
        message: Human-readable description of the result
        details: Additional contextual information
    """
    passed: bool
    message: str
    details: dict = field(default_factory=dict)


class BatchSizeStatus(Enum):
    """Status codes for batch size validation."""
    EMPTY_BATCH = 400
    VALID_BATCH = 202
    OVERSIZED_BATCH = 400


class SlidingWindowValidation:
    """Validates 24-hour sliding window behavior for pricing data.
    
    Invariants:
        - Prices older than 24 hours must be excluded from calculations
        - Prices within 24 hours must be included in calculations
        - Window boundary is inclusive at 24 hours
    """
    
    WINDOW_HOURS: int = 24
    WINDOW_SECONDS: int = 86400  # 24 * 3600
    
    def __init__(self, reference_time: Optional[datetime] = None):
        """Initialize validator with optional reference time.
        
        Args:
            reference_time: The reference point for the sliding window.
                          Defaults to current UTC time.
        """
        self.reference_time = reference_time or datetime.utcnow()
        self.window_start = self.reference_time - timedelta(hours=self.WINDOW_HOURS)
    
    def is_within_window(self, timestamp: datetime) -> bool:
        """Check if a timestamp falls within the 24h sliding window.
        
        Args:
            timestamp: The timestamp to check
            
        Returns:
            True if timestamp is within [window_start, reference_time]
        """
        return self.window_start <= timestamp <= self.reference_time
    
    def validate_price_timestamp(self, price_timestamp: datetime) -> ValidationResult:
        """Validate that a price timestamp is within the sliding window.
        
        Args:
            price_timestamp: Timestamp when the price was recorded
            
        Returns:
            ValidationResult with pass/fail status and details
        """
        within_window = self.is_within_window(price_timestamp)
        age_hours = (self.reference_time - price_timestamp).total_seconds() / 3600
        
        if within_window:
            return ValidationResult(
                passed=True,
                message=f"Price timestamp is within {self.WINDOW_HOURS}h window",
                details={
                    "timestamp": price_timestamp.isoformat(),
                    "age_hours": round(age_hours, 2),
                    "window_start": self.window_start.isoformat(),
                    "reference_time": self.reference_time.isoformat()
                }
            )
        else:
            return ValidationResult(
                passed=False,
                message=f"Price timestamp is outside {self.WINDOW_HOURS}h window",
                details={
                    "timestamp": price_timestamp.isoformat(),
                    "age_hours": round(age_hours, 2),
                    "window_start": self.window_start.isoformat(),
                    "reference_time": self.reference_time.isoformat(),
                    "error": "Price should be excluded from calculation"
                }
            )
    
    def validate_window_boundaries(self, prices: List[dict]) -> ValidationResult:
        """Validate a list of prices against sliding window boundaries.
        
        Args:
            prices: List of price records with 'timestamp' field
            
        Returns:
            ValidationResult summarizing boundary compliance
        """
        included_count = 0
        excluded_count = 0
        boundary_violations = []
        
        for price in prices:
            ts = price.get("timestamp")
            if ts is None:
                continue
            if isinstance(ts, str):
                ts = datetime.fromisoformat(ts.replace('Z', '+00:00'))
            
            if isinstance(ts, datetime) and self.is_within_window(ts):
                included_count += 1
            else:
                excluded_count += 1
                if price.get("included_in_calculation", False):
                    boundary_violations.append(price)
        
        passed = len(boundary_violations) == 0
        
        return ValidationResult(
            passed=passed,
            message=(
                f"Window validation: {included_count} included, "
                f"{excluded_count} excluded, {len(boundary_violations)} violations"
            ),
            details={
                "total_prices": len(prices),
                "included_count": included_count,
                "excluded_count": excluded_count,
                "boundary_violations": boundary_violations,
                "window_hours": self.WINDOW_HOURS
            }
        )


class ConcurrencyValidation:
    """Validates race condition and duplicate processing scenarios.
    
    Invariants:
        - Concurrent requests for the same SKU must not cause data corruption
        - Duplicate processing of the same message must be detected
        - Concurrent price updates must maintain consistency
    """
    
    MAX_DUPLICATE_RATE: float = 0.01  # 1% max acceptable duplicate rate
    CONSISTENCY_CHECK_INTERVAL: int = 100  # Check every N operations
    
    def __init__(self):
        """Initialize concurrency validator."""
        self.processed_ids: set = set()
        self.duplicate_count: int = 0
        self.total_count: int = 0
    
    def check_duplicate(self, operation_id: str) -> ValidationResult:
        """Check if an operation is a duplicate.
        
        Args:
            operation_id: Unique identifier for the operation
            
        Returns:
            ValidationResult indicating if duplicate was detected
        """
        self.total_count += 1
        
        if operation_id in self.processed_ids:
            self.duplicate_count += 1
            return ValidationResult(
                passed=False,
                message=f"Duplicate operation detected: {operation_id}",
                details={
                    "operation_id": operation_id,
                    "duplicate_count": self.duplicate_count,
                    "total_count": self.total_count,
                    "duplicate_rate": self.duplicate_count / self.total_count
                }
            )
        
        self.processed_ids.add(operation_id)
        return ValidationResult(
            passed=True,
            message=f"Operation is unique: {operation_id}",
            details={
                "operation_id": operation_id,
                "processed_count": len(self.processed_ids),
                "total_count": self.total_count
            }
        )
    
    def validate_race_condition_scenario(
        self,
        concurrent_requests: List[dict],
        final_state: dict
    ) -> ValidationResult:
        """Validate that concurrent requests maintain data consistency.
        
        Args:
            concurrent_requests: List of concurrent request records
            final_state: The expected final state after all requests
            
        Returns:
            ValidationResult for race condition analysis
        """
        sku = final_state.get("sku")
        expected_price = final_state.get("expected_price")
        actual_price = final_state.get("actual_price")
        
        # Check for lost updates
        lost_updates = len(concurrent_requests) - final_state.get("update_count", 0)
        
        # Check price consistency
        price_consistent = expected_price == actual_price if expected_price else True
        
        # Check for duplicate processing
        unique_requests = len(set(r.get("request_id") for r in concurrent_requests))
        duplicates = len(concurrent_requests) - unique_requests
        
        passed = price_consistent and lost_updates == 0 and duplicates == 0
        
        return ValidationResult(
            passed=passed,
            message=(
                f"Race condition check: {len(concurrent_requests)} concurrent, "
                f"{lost_updates} lost, {duplicates} duplicates"
            ),
            details={
                "sku": sku,
                "concurrent_requests": len(concurrent_requests),
                "expected_price": expected_price,
                "actual_price": actual_price,
                "price_consistent": price_consistent,
                "lost_updates": lost_updates,
                "duplicate_count": duplicates,
                "final_version": final_state.get("version")
            }
        )
    
    def validate_duplicate_rate(self) -> ValidationResult:
        """Validate that overall duplicate rate is within acceptable threshold.
        
        Returns:
            ValidationResult for duplicate rate compliance
        """
        if self.total_count == 0:
            return ValidationResult(
                passed=True,
                message="No operations processed yet",
                details={"duplicate_rate": 0.0, "threshold": self.MAX_DUPLICATE_RATE}
            )
        
        rate = self.duplicate_count / self.total_count
        passed = rate <= self.MAX_DUPLICATE_RATE
        
        return ValidationResult(
            passed=passed,
            message=(
                f"Duplicate rate: {rate:.4%} "
                f"({'PASS' if passed else 'FAIL'} - threshold: {self.MAX_DUPLICATE_RATE:.2%})"
            ),
            details={
                "duplicate_count": self.duplicate_count,
                "total_count": self.total_count,
                "duplicate_rate": rate,
                "threshold": self.MAX_DUPLICATE_RATE,
                "threshold_exceeded_by": max(0, rate - self.MAX_DUPLICATE_RATE)
            }
        )


class BatchContractValidation:
    """Validates batch size constraints for API contracts.
    
    Invariants:
        - 0 items: Must return HTTP 400 (invalid request)
        - 1-500 items: Must return HTTP 202 (accepted)
        - 501+ items: Must return HTTP 400 (batch too large)
        - Response must include processed count for valid batches
    """
    
    MIN_BATCH_SIZE: int = 1
    MAX_BATCH_SIZE: int = 500
    STATUS_EMPTY: int = 400
    STATUS_VALID: int = 202
    STATUS_OVERSIZED: int = 400
    
    def validate_batch_size(self, item_count: int) -> ValidationResult:
        """Validate batch size against contract constraints.
        
        Args:
            item_count: Number of items in the batch
            
        Returns:
            ValidationResult with expected status code and validation details
        """
        if item_count == 0:
            return ValidationResult(
                passed=False,
                message="Empty batch rejected (HTTP 400)",
                details={
                    "item_count": item_count,
                    "expected_status": self.STATUS_EMPTY,
                    "constraint": "batch must contain at least 1 item",
                    "valid_range": f"{self.MIN_BATCH_SIZE}..{self.MAX_BATCH_SIZE}"
                }
            )
        elif item_count > self.MAX_BATCH_SIZE:
            return ValidationResult(
                passed=False,
                message=f"Oversized batch rejected (HTTP 400)",
                details={
                    "item_count": item_count,
                    "expected_status": self.STATUS_OVERSIZED,
                    "constraint": f"batch exceeds maximum of {self.MAX_BATCH_SIZE} items",
                    "valid_range": f"{self.MIN_BATCH_SIZE}..{self.MAX_BATCH_SIZE}",
                    "excess_items": item_count - self.MAX_BATCH_SIZE
                }
            )
        else:
            return ValidationResult(
                passed=True,
                message=f"Valid batch size accepted (HTTP 202)",
                details={
                    "item_count": item_count,
                    "expected_status": self.STATUS_VALID,
                    "constraint": f"batch within valid range",
                    "valid_range": f"{self.MIN_BATCH_SIZE}..{self.MAX_BATCH_SIZE}"
                }
            )
    
    def validate_batch_response(
        self,
        item_count: int,
        actual_status: int,
        response_body: Optional[dict] = None
    ) -> ValidationResult:
        """Validate that API response matches contract for given batch size.
        
        Args:
            item_count: Number of items sent in the batch
            actual_status: HTTP status code returned by API
            response_body: Optional response body for additional validation
            
        Returns:
            ValidationResult comparing actual vs expected behavior
        """
        size_validation = self.validate_batch_size(item_count)
        expected_status = size_validation.details["expected_status"]
        
        status_match = actual_status == expected_status
        
        details = {
            "item_count": item_count,
            "expected_status": expected_status,
            "actual_status": actual_status,
            "status_match": status_match,
            "batch_valid": size_validation.passed
        }
        
        # Validate response body for valid batches
        if size_validation.passed and response_body:
            processed = response_body.get("processed_count", 0)
            details["processed_count"] = processed
            details["process_ratio"] = processed / item_count if item_count > 0 else 0
        
        passed = status_match
        
        if item_count == 0:
            message = f"Empty batch: expected {expected_status}, got {actual_status}"
        elif item_count > self.MAX_BATCH_SIZE:
            message = f"Oversized batch ({item_count} items): expected {expected_status}, got {actual_status}"
        else:
            message = f"Valid batch ({item_count} items): expected {expected_status}, got {actual_status}"
        
        return ValidationResult(
            passed=passed,
            message=message,
            details=details
        )
    
    def test_boundary_conditions(self) -> List[ValidationResult]:
        """Test all boundary conditions for batch contract.
        
        Returns:
            List of ValidationResults for boundary cases (0, 1, 500, 501)
        """
        boundary_cases = [0, 1, self.MAX_BATCH_SIZE, self.MAX_BATCH_SIZE + 1]
        results = []
        
        for count in boundary_cases:
            result = self.validate_batch_size(count)
            results.append(result)
        
        return results
    
    def get_contract_summary(self) -> dict:
        """Get a summary of the batch contract rules.
        
        Returns:
            Dictionary describing contract constraints
        """
        return {
            "min_batch_size": self.MIN_BATCH_SIZE,
            "max_batch_size": self.MAX_BATCH_SIZE,
            "empty_batch_status": self.STATUS_EMPTY,
            "valid_batch_status": self.STATUS_VALID,
            "oversized_batch_status": self.STATUS_OVERSIZED,
            "rules": [
                f"0 items → HTTP {self.STATUS_EMPTY} (rejected)",
                f"{self.MIN_BATCH_SIZE}..{self.MAX_BATCH_SIZE} items → HTTP {self.STATUS_VALID} (accepted)",
                f"{self.MAX_BATCH_SIZE + 1}+ items → HTTP {self.STATUS_OVERSIZED} (rejected)"
            ]
        }


class ValidationSuite:
    """Aggregates multiple validation checks for comprehensive test reporting."""
    
    def __init__(self):
        """Initialize validation suite with all validators."""
        self.sliding_window = SlidingWindowValidation()
        self.concurrency = ConcurrencyValidation()
        self.batch_contract = BatchContractValidation()
        self.results: List[ValidationResult] = []
    
    def add_result(self, result: ValidationResult) -> None:
        """Add a validation result to the suite."""
        self.results.append(result)
    
    def all_passed(self) -> bool:
        """Check if all validations in the suite passed."""
        return all(r.passed for r in self.results)
    
    def get_summary(self) -> dict:
        """Get a summary of all validation results."""
        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        
        return {
            "total": len(self.results),
            "passed": passed,
            "failed": failed,
            "success_rate": passed / len(self.results) if self.results else 0,
            "all_passed": self.all_passed(),
            "failures": [
                {"message": r.message, "details": r.details}
                for r in self.results if not r.passed
            ]
        }
