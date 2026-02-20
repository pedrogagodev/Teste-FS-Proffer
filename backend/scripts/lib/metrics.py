"""Metrics collection module for load testing.

This module provides thread-safe metrics collection for API load tests,
including request latencies, RPS tracking, and system resource monitoring.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class RequestMetrics:
    """Represents a single request's metrics.
    
    Attributes:
        timestamp: Unix timestamp when the request was made
        latency_ms: Request latency in milliseconds
        status_code: HTTP status code returned
        error: Optional error message if request failed
    """
    timestamp: float
    latency_ms: float
    status_code: int
    error: Optional[str] = None


@dataclass
class MetricsSummary:
    """Summary of collected metrics.
    
    Attributes:
        total_requests: Total number of requests recorded
        successful_requests: Number of successful requests (2xx status)
        failed_requests: Number of failed requests (non-2xx status)
        p50_latency_ms: 50th percentile latency (median)
        p95_latency_ms: 95th percentile latency
        p99_latency_ms: 99th percentile latency
        min_latency_ms: Minimum latency observed
        max_latency_ms: Maximum latency observed
        mean_latency_ms: Average latency
        rps: Current requests per second
        duration_seconds: Total duration of test
    """
    total_requests: int
    successful_requests: int
    failed_requests: int
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    mean_latency_ms: float
    rps: float
    duration_seconds: float


class MetricsCollector:
    """Thread-safe metrics collector for load testing.
    
    Records request metrics in a thread-safe manner and provides
    statistical analysis including percentiles and RPS calculation.
    
    Example:
        collector = MetricsCollector()
        collector.record_request(latency_ms=100.5, status_code=200)
        collector.record_request(latency_ms=150.2, status_code=500, error="Timeout")
        
        summary = collector.get_summary()
        print(f"P95: {summary.p95_latency_ms}ms")
        
        collector.export_to_json("metrics.json")
    """
    
    def __init__(self) -> None:
        """Initialize the metrics collector."""
        self._metrics: list[RequestMetrics] = []
        self._lock = threading.Lock()
        self._start_time: Optional[float] = None
        self._last_rps_calculation: float = 0.0
        self._current_rps: float = 0.0
        self._request_count_at_last_calc: int = 0
    
    def start(self) -> None:
        """Start the metrics collection timer."""
        self._start_time = time.time()
    
    def record_request(
        self,
        latency_ms: float,
        status_code: int,
        error: Optional[str] = None
    ) -> None:
        """Record a request metric in a thread-safe manner.
        
        Args:
            latency_ms: Request latency in milliseconds
            status_code: HTTP status code
            error: Optional error message
        """
        metric = RequestMetrics(
            timestamp=time.time(),
            latency_ms=latency_ms,
            status_code=status_code,
            error=error
        )
        
        with self._lock:
            self._metrics.append(metric)
            
            now = time.time()
            if now - self._last_rps_calculation >= 1.0:
                current_count = len(self._metrics)
                time_delta = now - self._last_rps_calculation
                request_delta = current_count - self._request_count_at_last_calc
                
                if time_delta > 0:
                    self._current_rps = request_delta / time_delta
                
                self._last_rps_calculation = now
                self._request_count_at_last_calc = current_count
    
    def _calculate_percentile(self, latencies: list[float], percentile: float) -> float:
        """Calculate a percentile value from a sorted list of latencies.
        
        Args:
            latencies: Sorted list of latency values
            percentile: Percentile to calculate (0-100)
            
        Returns:
            The calculated percentile value
        """
        if not latencies:
            return 0.0
        
        n = len(latencies)
        index = (percentile / 100.0) * (n - 1)
        lower = int(index)
        upper = lower + 1
        
        if upper >= n:
            return latencies[lower]
        
        fraction = index - lower
        return latencies[lower] + fraction * (latencies[upper] - latencies[lower])
    
    def get_summary(self) -> MetricsSummary:
        """Generate a summary of collected metrics.
        
        Returns:
            MetricsSummary object with calculated statistics
        """
        with self._lock:
            metrics = list(self._metrics)
        
        if not metrics:
            duration = 0.0
            if self._start_time:
                duration = time.time() - self._start_time
            
            return MetricsSummary(
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                p50_latency_ms=0.0,
                p95_latency_ms=0.0,
                p99_latency_ms=0.0,
                min_latency_ms=0.0,
                max_latency_ms=0.0,
                mean_latency_ms=0.0,
                rps=0.0,
                duration_seconds=duration
            )
        
        latencies = sorted(m.latency_ms for m in metrics)
        total = len(metrics)
        successful = sum(1 for m in metrics if 200 <= m.status_code < 300)
        failed = total - successful
        
        duration = time.time() - (self._start_time or metrics[0].timestamp)
        
        if duration > 0:
            rps = total / duration
        else:
            rps = self._current_rps
        
        return MetricsSummary(
            total_requests=total,
            successful_requests=successful,
            failed_requests=failed,
            p50_latency_ms=self._calculate_percentile(latencies, 50),
            p95_latency_ms=self._calculate_percentile(latencies, 95),
            p99_latency_ms=self._calculate_percentile(latencies, 99),
            min_latency_ms=min(latencies),
            max_latency_ms=max(latencies),
            mean_latency_ms=sum(latencies) / total,
            rps=rps,
            duration_seconds=duration
        )
    
    def get_current_rps(self) -> float:
        """Get the current requests per second.
        
        Returns:
            Current RPS value
        """
        with self._lock:
            return self._current_rps
    
    def export_to_json(self, filepath: str) -> None:
        """Export metrics to JSON file.
        
        Args:
            filepath: Path to output JSON file
        """
        summary = self.get_summary()
        
        with self._lock:
            raw_metrics = [asdict(m) for m in self._metrics]
        
        data = {
            "summary": asdict(summary),
            "raw_metrics": raw_metrics
        }
        
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
    
    def reset(self) -> None:
        """Reset all collected metrics."""
        with self._lock:
            self._metrics.clear()
            self._start_time = None
            self._current_rps = 0.0
            self._last_rps_calculation = 0.0
            self._request_count_at_last_calc = 0


@dataclass
class ResourceSnapshot:
    """Snapshot of system resources at a point in time.
    
    Attributes:
        timestamp: Unix timestamp
        cpu_percent: CPU usage percentage
        memory_percent: Memory usage percentage
        memory_used_mb: Used memory in MB
        io_read_bytes: Bytes read since last snapshot
        io_write_bytes: Bytes written since last snapshot
    """
    timestamp: float
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    io_read_bytes: int
    io_write_bytes: int


@dataclass
class ResourceStats:
    """Statistics for system resource usage.
    
    Attributes:
        avg_cpu_percent: Average CPU usage
        max_cpu_percent: Maximum CPU usage
        avg_memory_percent: Average memory usage
        max_memory_percent: Maximum memory usage
        avg_memory_used_mb: Average memory used in MB
        max_memory_used_mb: Maximum memory used in MB
        total_io_read_bytes: Total bytes read
        total_io_write_bytes: Total bytes written
        duration_seconds: Duration of monitoring
    """
    avg_cpu_percent: float
    max_cpu_percent: float
    avg_memory_percent: float
    max_memory_percent: float
    avg_memory_used_mb: float
    max_memory_used_mb: float
    total_io_read_bytes: int
    total_io_write_bytes: int
    duration_seconds: float


class SystemObserver:
    """Monitors system resources (CPU, memory, IO) in a background thread.
    
    Runs in a separate thread and samples system metrics every second.
    Uses standard library only (no psutil dependency).
    
    Example:
        observer = SystemObserver()
        observer.start()
        
        # ... run your test ...
        
        observer.stop()
        stats = observer.get_stats()
        print(f"Avg CPU: {stats.avg_cpu_percent}%")
    """
    
    def __init__(self, interval_seconds: float = 1.0) -> None:
        """Initialize the system observer.
        
        Args:
            interval_seconds: Sampling interval in seconds (default: 1.0)
        """
        self._interval = interval_seconds
        self._snapshots: list[ResourceSnapshot] = []
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._last_cpu_times: Optional[tuple[float, float]] = None
        self._last_io_stats: Optional[tuple[int, int]] = None
    
    def _get_cpu_usage(self) -> float:
        """Calculate CPU usage percentage using /proc/stat.
        
        Returns:
            CPU usage percentage (0-100)
        """
        try:
            with open("/proc/stat", "r") as f:
                line = f.readline()
            
            fields = line.split()[1:]
            times = [int(x) for x in fields]
            
            idle_time = times[3]
            total_time = sum(times)
            
            if self._last_cpu_times is None:
                self._last_cpu_times = (idle_time, total_time)
                return 0.0
            
            last_idle, last_total = self._last_cpu_times
            idle_delta = idle_time - last_idle
            total_delta = total_time - last_total
            
            self._last_cpu_times = (idle_time, total_time)
            
            if total_delta > 0:
                return 100.0 * (1.0 - idle_delta / total_delta)
            return 0.0
            
        except (FileNotFoundError, PermissionError, IndexError):
            return 0.0
    
    def _get_memory_usage(self) -> tuple[float, float]:
        """Get memory usage from /proc/meminfo.
        
        Returns:
            Tuple of (memory_percent, memory_used_mb)
        """
        try:
            mem_info: dict[str, int] = {}
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    key, value = line.split(":")
                    num = int(value.strip().split()[0])
                    mem_info[key.strip()] = num
            
            total = mem_info.get("MemTotal", 0)
            available = mem_info.get("MemAvailable", 0)
            
            if total > 0:
                used = total - available
                percent = 100.0 * used / total
                used_mb = used / 1024.0
                return percent, used_mb
            
            return 0.0, 0.0
            
        except (FileNotFoundError, PermissionError, KeyError):
            return 0.0, 0.0
    
    def _get_io_stats(self) -> tuple[int, int]:
        """Get IO statistics from /proc/diskstats.
        
        Returns:
            Tuple of (read_bytes, write_bytes)
        """
        try:
            total_read = 0
            total_write = 0
            
            with open("/proc/diskstats", "r") as f:
                for line in f:
                    fields = line.split()
                    if len(fields) >= 10:
                        read_sectors = int(fields[5])
                        write_sectors = int(fields[9])
                        total_read += read_sectors * 512
                        total_write += write_sectors * 512
            
            return total_read, total_write
            
        except (FileNotFoundError, PermissionError, ValueError):
            return 0, 0
    
    def _collect_sample(self) -> ResourceSnapshot:
        """Collect a single resource snapshot.
        
        Returns:
            ResourceSnapshot with current system state
        """
        cpu_percent = self._get_cpu_usage()
        memory_percent, memory_used_mb = self._get_memory_usage()
        
        io_read, io_write = self._get_io_stats()
        
        if self._last_io_stats is not None:
            last_read, last_write = self._last_io_stats
            read_delta = io_read - last_read
            write_delta = io_write - last_write
        else:
            read_delta = 0
            write_delta = 0
        
        self._last_io_stats = (io_read, io_write)
        
        return ResourceSnapshot(
            timestamp=time.time(),
            cpu_percent=cpu_percent,
            memory_percent=memory_percent,
            memory_used_mb=memory_used_mb,
            io_read_bytes=read_delta,
            io_write_bytes=write_delta
        )
    
    def _monitoring_loop(self) -> None:
        """Main monitoring loop running in background thread."""
        snapshot = self._collect_sample()
        with self._lock:
            self._snapshots.append(snapshot)
        
        while not self._stop_event.is_set():
            time.sleep(self._interval)
            
            if self._stop_event.is_set():
                break
            
            snapshot = self._collect_sample()
            with self._lock:
                self._snapshots.append(snapshot)
    
    def start(self) -> None:
        """Start the system monitoring in a background thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        
        self._stop_event.clear()
        self._snapshots.clear()
        self._last_cpu_times = None
        self._last_io_stats = None
        
        self._thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._thread.start()
    
    def stop(self) -> None:
        """Stop the system monitoring thread."""
        self._stop_event.set()
        
        if self._thread is not None:
            self._thread.join(timeout=self._interval + 0.5)
            self._thread = None
    
    def get_stats(self) -> ResourceStats:
        """Calculate statistics from collected snapshots.
        
        Returns:
            ResourceStats with average and max values
        """
        with self._lock:
            snapshots = list(self._snapshots)
        
        if not snapshots:
            return ResourceStats(
                avg_cpu_percent=0.0,
                max_cpu_percent=0.0,
                avg_memory_percent=0.0,
                max_memory_percent=0.0,
                avg_memory_used_mb=0.0,
                max_memory_used_mb=0.0,
                total_io_read_bytes=0,
                total_io_write_bytes=0,
                duration_seconds=0.0
            )
        
        cpu_values = [s.cpu_percent for s in snapshots]
        memory_percent_values = [s.memory_percent for s in snapshots]
        memory_used_values = [s.memory_used_mb for s in snapshots]
        
        duration = snapshots[-1].timestamp - snapshots[0].timestamp
        
        return ResourceStats(
            avg_cpu_percent=sum(cpu_values) / len(cpu_values),
            max_cpu_percent=max(cpu_values),
            avg_memory_percent=sum(memory_percent_values) / len(memory_percent_values),
            max_memory_percent=max(memory_percent_values),
            avg_memory_used_mb=sum(memory_used_values) / len(memory_used_values),
            max_memory_used_mb=max(memory_used_values),
            total_io_read_bytes=sum(s.io_read_bytes for s in snapshots),
            total_io_write_bytes=sum(s.io_write_bytes for s in snapshots),
            duration_seconds=duration
        )
    
    def is_running(self) -> bool:
        """Check if the monitoring thread is running.
        
        Returns:
            True if monitoring is active
        """
        return self._thread is not None and self._thread.is_alive()


def create_metrics_collector() -> MetricsCollector:
    """Create and start a new metrics collector.
    
    Returns:
        Started MetricsCollector instance
    """
    collector = MetricsCollector()
    collector.start()
    return collector


def create_system_observer(interval_seconds: float = 1.0) -> SystemObserver:
    """Create and start a new system observer.
    
    Args:
        interval_seconds: Sampling interval in seconds
        
    Returns:
        Started SystemObserver instance
    """
    observer = SystemObserver(interval_seconds=interval_seconds)
    observer.start()
    return observer