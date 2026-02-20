"""Baseline Comparison Module for Load Test Benchmarking.

This module provides functionality to compare current load test results
against historical baselines to detect performance regressions.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class ComparisonStatus(Enum):
    """Status of a metric comparison against baseline."""
    IMPROVED = "improved"
    REGRESSED = "regressed"
    STABLE = "stable"


@dataclass
class MetricComparison:
    """Result of comparing a single metric against baseline.
    
    Attributes:
        metric_name: Name of the metric being compared
        baseline_value: Historical baseline value
        current_value: Current test value
        status: Whether improved, regressed, or stable
        change_percentage: Percentage change from baseline
        threshold: Threshold used for regression detection (default 10%)
    """
    metric_name: str
    baseline_value: float
    current_value: float
    status: ComparisonStatus
    change_percentage: float
    threshold: float = 10.0


@dataclass
class BaselineData:
    """Structure for baseline data stored in JSON.
    
    Attributes:
        timestamp: ISO format timestamp when baseline was created
        metrics: Dictionary of metric names to values
        thresholds: Optional custom thresholds per metric
        metadata: Optional metadata about the test run
    """
    timestamp: str
    metrics: dict[str, float]
    thresholds: dict[str, float] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ComparisonReport:
    """Complete comparison report between baseline and current run.
    
    Attributes:
        baseline_timestamp: When the baseline was recorded
        current_timestamp: When current test ran
        comparisons: List of individual metric comparisons
        has_regression: Whether any metric regressed beyond threshold
        improvements: List of improved metrics
        regressions: List of regressed metrics
        stable: List of stable metrics
    """
    baseline_timestamp: str
    current_timestamp: str
    comparisons: list[MetricComparison]
    has_regression: bool
    improvements: list[MetricComparison] = field(default_factory=list)
    regressions: list[MetricComparison] = field(default_factory=list)
    stable: list[MetricComparison] = field(default_factory=list)


class BenchmarkComparator:
    """Compares load test results against historical baselines.
    
    This class handles loading, comparing, and saving benchmark baselines
    to track performance over time and detect regressions.
    
    Example:
        comparator = BenchmarkComparator()
        baseline = comparator.load_baseline("baseline.json")
        report = comparator.compare(baseline.metrics, current_metrics)
        if report.has_regression:
            print("Performance regression detected!")
    """

    def __init__(self, default_threshold: float = 10.0) -> None:
        """Initialize the comparator with default settings.
        
        Args:
            default_threshold: Default percentage threshold for regression
                             detection (default: 10%)
        """
        self.default_threshold = default_threshold

    def load_baseline(self, baseline_path: str | Path) -> BaselineData:
        """Load baseline data from a JSON file.
        
        Args:
            baseline_path: Path to the baseline JSON file
            
        Returns:
            BaselineData object containing the loaded baseline
            
        Raises:
            FileNotFoundError: If the baseline file does not exist
            json.JSONDecodeError: If the file contains invalid JSON
            KeyError: If required fields are missing from the JSON
        """
        path = Path(baseline_path)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        return BaselineData(
            timestamp=data["timestamp"],
            metrics=data["metrics"],
            thresholds=data.get("thresholds", {}),
            metadata=data.get("metadata", {})
        )

    def save_baseline(
        self,
        baseline_path: str | Path,
        metrics: dict[str, float],
        thresholds: dict[str, float] | None = None,
        metadata: dict[str, Any] | None = None
    ) -> None:
        """Save current metrics as a new baseline.
        
        Args:
            baseline_path: Path where to save the baseline JSON
            metrics: Dictionary of metric names to values
            thresholds: Optional custom thresholds per metric
            metadata: Optional metadata about the test run
        """
        path = Path(baseline_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        baseline = BaselineData(
            timestamp=datetime.utcnow().isoformat(),
            metrics=metrics,
            thresholds=thresholds or {},
            metadata=metadata or {}
        )
        
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(baseline), f, indent=2)

    def compare(
        self,
        baseline_metrics: dict[str, float],
        current_metrics: dict[str, float],
        custom_thresholds: dict[str, float] | None = None
    ) -> ComparisonReport:
        """Compare current metrics against baseline.
        
        For each metric:
        - If current > baseline by more than threshold: REGRESSED
        - If current < baseline by more than threshold: IMPROVED
        - Otherwise: STABLE
        
        Note: For metrics where lower is better (like latency, error_rate),
        the comparison is inverted. This should be handled by negating
        the metric values before comparison, or using custom logic.
        
        Args:
            baseline_metrics: Historical baseline metrics
            current_metrics: Current test metrics
            custom_thresholds: Optional per-metric thresholds
            
        Returns:
            ComparisonReport with detailed comparison results
        """
        thresholds = custom_thresholds or {}
        comparisons: list[MetricComparison] = []
        improvements: list[MetricComparison] = []
        regressions: list[MetricComparison] = []
        stable: list[MetricComparison] = []
        has_regression = False
        
        # Get all unique metric names
        all_metrics = set(baseline_metrics.keys()) | set(current_metrics.keys())
        
        for metric_name in all_metrics:
            baseline_value = baseline_metrics.get(metric_name, 0.0)
            current_value = current_metrics.get(metric_name, 0.0)
            
            # Skip if baseline doesn't exist for this metric
            if metric_name not in baseline_metrics:
                continue
                
            threshold = thresholds.get(metric_name, self.default_threshold)
            
            # Calculate percentage change
            if baseline_value == 0:
                change_percentage = 100.0 if current_value > 0 else 0.0
            else:
                change_percentage = ((current_value - baseline_value) / baseline_value) * 100
            
            # Determine status based on threshold
            if change_percentage > threshold:
                status = ComparisonStatus.REGRESSED
                has_regression = True
            elif change_percentage < -threshold:
                status = ComparisonStatus.IMPROVED
            else:
                status = ComparisonStatus.STABLE
            
            comparison = MetricComparison(
                metric_name=metric_name,
                baseline_value=baseline_value,
                current_value=current_value,
                status=status,
                change_percentage=change_percentage,
                threshold=threshold
            )
            
            comparisons.append(comparison)
            
            if status == ComparisonStatus.IMPROVED:
                improvements.append(comparison)
            elif status == ComparisonStatus.REGRESSED:
                regressions.append(comparison)
            else:
                stable.append(comparison)
        
        return ComparisonReport(
            baseline_timestamp=datetime.utcnow().isoformat(),
            current_timestamp=datetime.utcnow().isoformat(),
            comparisons=comparisons,
            has_regression=has_regression,
            improvements=improvements,
            regressions=regressions,
            stable=stable
        )

    def has_regression(
        self,
        baseline_metrics: dict[str, float],
        current_metrics: dict[str, float],
        custom_thresholds: dict[str, float] | None = None
    ) -> bool:
        """Quick check if any metric has regressed beyond threshold.
        
        This is a convenience method that performs the comparison
        and returns only the regression status.
        
        Args:
            baseline_metrics: Historical baseline metrics
            current_metrics: Current test metrics
            custom_thresholds: Optional per-metric thresholds
            
        Returns:
            True if any metric regressed beyond threshold, False otherwise
        """
        report = self.compare(baseline_metrics, current_metrics, custom_thresholds)
        return report.has_regression

    def create_baseline_from_report(
        self,
        report_path: str | Path,
        metric_keys: list[str] | None = None
    ) -> dict[str, float]:
        """Extract metrics from a JSON report to create baseline data.
        
        Args:
            report_path: Path to the JSON report file
            metric_keys: Specific keys to extract (if None, extracts common metrics)
            
        Returns:
            Dictionary of metric names to values
        """
        path = Path(report_path)
        with open(path, "r", encoding="utf-8") as f:
            report = json.load(f)
        
        if metric_keys:
            return {key: report.get(key, 0.0) for key in metric_keys}
        
        # Extract common load test metrics
        default_keys = [
            "rps", "p50_latency", "p95_latency", "p99_latency",
            "error_rate", "throughput"
        ]
        
        metrics: dict[str, float] = {}
        for key in default_keys:
            if key in report:
                metrics[key] = float(report[key])
        
        return metrics


def format_comparison_report(report: ComparisonReport) -> str:
    """Format a comparison report as a human-readable string.
    
    Args:
        report: The comparison report to format
        
    Returns:
        Formatted string representation of the report
    """
    lines = [
        "=" * 60,
        "BASELINE COMPARISON REPORT",
        "=" * 60,
        f"Baseline: {report.baseline_timestamp}",
        f"Current:  {report.current_timestamp}",
        "",
        f"SUMMARY: {len(report.improvements)} improved, "
        f"{len(report.regressions)} regressed, "
        f"{len(report.stable)} stable",
        ""
    ]
    
    if report.regressions:
        lines.append("REGRESSIONS (Action Required):")
        for comp in report.regressions:
            lines.append(
                f"  ⚠️  {comp.metric_name}: "
                f"{comp.baseline_value:.2f} → {comp.current_value:.2f} "
                f"(+{comp.change_percentage:.1f}%)"
            )
        lines.append("")
    
    if report.improvements:
        lines.append("IMPROVEMENTS:")
        for comp in report.improvements:
            lines.append(
                f"  ✓  {comp.metric_name}: "
                f"{comp.baseline_value:.2f} → {comp.current_value:.2f} "
                f"({comp.change_percentage:.1f}%)"
            )
        lines.append("")
    
    if report.stable:
        lines.append("STABLE METRICS:")
        for comp in report.stable:
            lines.append(
                f"  •  {comp.metric_name}: "
                f"{comp.current_value:.2f} "
                f"({comp.change_percentage:+.1f}%)"
            )
        lines.append("")
    
    if report.has_regression:
        lines.append("⚠️  REGRESSION DETECTED - Review required before deployment")
    else:
        lines.append("✓  All metrics within acceptable thresholds")
    
    lines.append("=" * 60)
    
    return "\n".join(lines)
