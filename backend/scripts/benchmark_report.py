#!/usr/bin/env python3
"""Benchmark Report Generator for SmartPrice Load Testing."""

from __future__ import annotations

import argparse
import base64
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')


@dataclass
class BenchmarkMetadata:
    timestamp: str
    version: str = "1.0.0"
    environment: str = "test"


@dataclass
class ThroughputResults:
    rps: float
    total_requests: int
    success_count: int
    failed_count: int


@dataclass
class LatencyResults:
    p50: float
    p95: float
    p99: float
    max: float
    min: float
    mean: float


@dataclass
class ErrorBreakdown:
    rate: float
    by_code: dict[str, int] = field(default_factory=dict)


@dataclass
class ComplianceResult:
    required: float
    achieved: float
    percentage: float
    status: str


@dataclass
class FullBenchmarkReport:
    metadata: BenchmarkMetadata
    api_results: dict[str, Any] = field(default_factory=dict)
    worker_results: dict[str, Any] = field(default_factory=dict)
    compliance: dict[str, ComplianceResult] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)
    baseline_comparison: dict[str, Any] | None = None


class ChartGenerator:
    """Generates charts for benchmark reports."""
    
    def __init__(self, output_dir: str = "results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_throughput_chart(
        self,
        timestamps: list[float],
        rps_values: list[float],
        target_rps: float | None = None,
        filename: str = "throughput.png"
    ) -> str:
        """Generate throughput over time chart."""
        fig, ax = plt.subplots(figsize=(10, 6))
        
        ax.plot(timestamps, rps_values, 'b-', linewidth=2, label='Actual RPS')
        
        if target_rps:
            ax.axhline(y=target_rps, color='r', linestyle='--', 
                      linewidth=2, label=f'Target ({target_rps} RPS)')
        
        ax.set_xlabel('Time (seconds)')
        ax.set_ylabel('Requests Per Second')
        ax.set_title('Throughput Over Time')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        return str(filepath)
    
    def generate_latency_histogram(
        self,
        latencies: list[float],
        filename: str = "latency_histogram.png"
    ) -> str:
        """Generate latency distribution histogram."""
        fig, ax = plt.subplots(figsize=(10, 6))
        
        ax.hist(latencies, bins=50, color='steelblue', edgecolor='black', alpha=0.7)
        ax.axvline(x=500, color='r', linestyle='--', linewidth=2, label='Target (500ms)')
        
        ax.set_xlabel('Latency (ms)')
        ax.set_ylabel('Frequency')
        ax.set_title('Latency Distribution')
        ax.legend()
        ax.grid(True, alpha=0.3, axis='y')
        
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        return str(filepath)
    
    def generate_error_chart(
        self,
        timestamps: list[float],
        error_rates: list[float],
        filename: str = "error_rate.png"
    ) -> str:
        """Generate error rate over time chart."""
        fig, ax = plt.subplots(figsize=(10, 6))
        
        ax.plot(timestamps, error_rates, 'r-', linewidth=2)
        ax.axhline(y=1.0, color='orange', linestyle='--', 
                  linewidth=2, label='Target (1%)')
        
        ax.set_xlabel('Time (seconds)')
        ax.set_ylabel('Error Rate (%)')
        ax.set_title('Error Rate Over Time')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        return str(filepath)
    
    def generate_resource_chart(
        self,
        timestamps: list[float],
        cpu_values: list[float],
        memory_values: list[float],
        filename: str = "resources.png"
    ) -> str:
        """Generate resource usage chart."""
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
        
        ax1.plot(timestamps, cpu_values, 'b-', linewidth=2)
        ax1.set_ylabel('CPU (%)')
        ax1.set_title('CPU Usage')
        ax1.grid(True, alpha=0.3)
        
        ax2.plot(timestamps, memory_values, 'g-', linewidth=2)
        ax2.set_xlabel('Time (seconds)')
        ax2.set_ylabel('Memory (%)')
        ax2.set_title('Memory Usage')
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        return str(filepath)


class HTMLReportGenerator:
    """Generates HTML benchmark reports."""
    
    def __init__(self, chart_generator: ChartGenerator):
        self.chart_gen = chart_generator
    
    def _image_to_base64(self, filepath: str) -> str:
        """Convert image file to base64 string."""
        with open(filepath, "rb") as f:
            return base64.b64encode(f.read()).decode()
    
    def generate(
        self,
        report: FullBenchmarkReport,
        output_path: str,
        include_charts: bool = True
    ) -> None:
        """Generate HTML report."""
        charts = {}
        
        if include_charts and report.api_results:
            api_data = report.api_results
            if "timestamps" in api_data and "rps_values" in api_data:
                chart_path = self.chart_gen.generate_throughput_chart(
                    api_data["timestamps"],
                    api_data["rps_values"],
                    api_data.get("target_rps")
                )
                charts["throughput"] = self._image_to_base64(chart_path)
        
        html = self._build_html(report, charts)
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
    
    def _build_html(
        self,
        report: FullBenchmarkReport,
        charts: dict[str, str]
    ) -> str:
        """Build HTML content."""
        status_color = "green" if all(
            c.status == "PASS" for c in report.compliance.values()
        ) else "red"
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SmartPrice Benchmark Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            margin: 0 0 10px 0;
            font-size: 2.5em;
        }}
        .header .timestamp {{
            opacity: 0.9;
            font-size: 0.9em;
        }}
        .status-badge {{
            display: inline-block;
            padding: 10px 20px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 1.2em;
            background: {status_color};
            color: white;
            margin-top: 15px;
        }}
        .section {{
            background: white;
            padding: 25px;
            border-radius: 10px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .section h2 {{
            margin-top: 0;
            color: #333;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }}
        .metric-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }}
        .metric-card {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }}
        .metric-value {{
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
        }}
        .metric-label {{
            color: #666;
            margin-top: 5px;
        }}
        .compliance-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        .compliance-table th,
        .compliance-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        .compliance-table th {{
            background: #f8f9fa;
            font-weight: 600;
        }}
        .pass {{ color: #28a745; font-weight: bold; }}
        .fail {{ color: #dc3545; font-weight: bold; }}
        .chart {{
            text-align: center;
            margin: 20px 0;
        }}
        .chart img {{
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .recommendations {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 15px;
            margin: 10px 0;
        }}
        .recommendations ul {{
            margin: 10px 0;
            padding-left: 20px;
        }}
        .recommendations li {{
            margin: 5px 0;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>SmartPrice Benchmark Report</h1>
        <div class="timestamp">Generated: {report.metadata.timestamp}</div>
        <div class="status-badge">
            {'PASS' if all(c.status == "PASS" for c in report.compliance.values()) else 'FAIL'}
        </div>
    </div>
"""
        
        if report.api_results:
            html += self._build_api_section(report.api_results, charts)
        
        if report.worker_results:
            html += self._build_worker_section(report.worker_results)
        
        if report.compliance:
            html += self._build_compliance_section(report.compliance)
        
        if report.recommendations:
            html += self._build_recommendations_section(report.recommendations)
        
        html += """
</body>
</html>
"""
        return html
    
    def _build_api_section(
        self,
        api_results: dict[str, Any],
        charts: dict[str, str]
    ) -> str:
        """Build API results section."""
        throughput = api_results.get("throughput", {})
        latency = api_results.get("latency", {})
        errors = api_results.get("errors", {})
        
        html = """
    <div class="section">
        <h2>API Load Test Results</h2>
        <div class="metric-grid">
"""
        
        if throughput:
            html += f"""
            <div class="metric-card">
                <div class="metric-value">{throughput.get('rps', 0):.1f}</div>
                <div class="metric-label">RPS</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{throughput.get('total_requests', 0):,}</div>
                <div class="metric-label">Total Requests</div>
            </div>
"""
        
        if latency:
            html += f"""
            <div class="metric-card">
                <div class="metric-value">{latency.get('p95', 0):.0f}ms</div>
                <div class="metric-label">P95 Latency</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{latency.get('p99', 0):.0f}ms</div>
                <div class="metric-label">P99 Latency</div>
            </div>
"""
        
        html += """
        </div>
"""
        
        if "throughput" in charts:
            html += f"""
        <div class="chart">
            <img src="data:image/png;base64,{charts['throughput']}" alt="Throughput Chart">
        </div>
"""
        
        html += """
    </div>
"""
        return html
    
    def _build_worker_section(self, worker_results: dict[str, Any]) -> str:
        """Build worker results section."""
        publishing = worker_results.get("publishing", {})
        processing = worker_results.get("processing", {})
        
        html = """
    <div class="section">
        <h2>Worker Processing Results</h2>
        <div class="metric-grid">
"""
        
        if publishing:
            html += f"""
            <div class="metric-card">
                <div class="metric-value">{publishing.get('published_count', 0):,}</div>
                <div class="metric-label">Messages Published</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{publishing.get('avg_rate', 0):.1f}</div>
                <div class="metric-label">Publish Rate (msg/s)</div>
            </div>
"""
        
        if processing:
            html += f"""
            <div class="metric-card">
                <div class="metric-value">{processing.get('processed_count', 0):,}</div>
                <div class="metric-label">Messages Processed</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{processing.get('avg_rate', 0):.1f}</div>
                <div class="metric-label">Processing Rate (msg/s)</div>
            </div>
"""
        
        html += """
        </div>
    </div>
"""
        return html
    
    def _build_compliance_section(
        self,
        compliance: dict[str, ComplianceResult]
    ) -> str:
        """Build compliance section."""
        html = """
    <div class="section">
        <h2>Compliance Check</h2>
        <table class="compliance-table">
            <thead>
                <tr>
                    <th>Requirement</th>
                    <th>Required</th>
                    <th>Achieved</th>
                    <th>Percentage</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
"""
        
        for name, result in compliance.items():
            status_class = "pass" if result.status == "PASS" else "fail"
            html += f"""
                <tr>
                    <td>{name}</td>
                    <td>{result.required:.1f}</td>
                    <td>{result.achieved:.1f}</td>
                    <td>{result.percentage:.1f}%</td>
                    <td class="{status_class}">{result.status}</td>
                </tr>
"""
        
        html += """
            </tbody>
        </table>
    </div>
"""
        return html
    
    def _build_recommendations_section(self, recommendations: list[str]) -> str:
        """Build recommendations section."""
        html = """
    <div class="section">
        <h2>Recommendations</h2>
        <div class="recommendations">
            <ul>
"""
        
        for rec in recommendations:
            html += f"""
                <li>{rec}</li>
"""
        
        html += """
            </ul>
        </div>
    </div>
"""
        return html


class MarkdownReportGenerator:
    """Generates Markdown benchmark reports."""
    
    def generate(
        self,
        report: FullBenchmarkReport,
        output_path: str
    ) -> None:
        """Generate Markdown report."""
        md = self._build_markdown(report)
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(md)
    
    def _build_markdown(self, report: FullBenchmarkReport) -> str:
        """Build Markdown content."""
        all_pass = all(c.status == "PASS" for c in report.compliance.values())
        status_badge = "✅ PASS" if all_pass else "❌ FAIL"
        
        md = f"""# SmartPrice Benchmark Report

**Generated:** {report.metadata.timestamp}

**Status:** {status_badge}

---

"""
        
        if report.api_results:
            md += self._build_api_markdown(report.api_results)
        
        if report.worker_results:
            md += self._build_worker_markdown(report.worker_results)
        
        if report.compliance:
            md += self._build_compliance_markdown(report.compliance)
        
        if report.recommendations:
            md += self._build_recommendations_markdown(report.recommendations)
        
        return md
    
    def _build_api_markdown(self, api_results: dict[str, Any]) -> str:
        """Build API results markdown."""
        throughput = api_results.get("throughput", {})
        latency = api_results.get("latency", {})
        
        md = """## API Load Test Results

| Metric | Value |
|--------|-------|
"""
        
        if throughput:
            md += f"| RPS | {throughput.get('rps', 0):.1f} |\n"
            md += f"| Total Requests | {throughput.get('total_requests', 0):,} |\n"
            md += f"| Success Rate | {(1 - throughput.get('error_rate', 0)) * 100:.2f}% |\n"
        
        if latency:
            md += f"| P50 Latency | {latency.get('p50', 0):.0f}ms |\n"
            md += f"| P95 Latency | {latency.get('p95', 0):.0f}ms |\n"
            md += f"| P99 Latency | {latency.get('p99', 0):.0f}ms |\n"
        
        md += "\n"
        return md
    
    def _build_worker_markdown(self, worker_results: dict[str, Any]) -> str:
        """Build worker results markdown."""
        publishing = worker_results.get("publishing", {})
        processing = worker_results.get("processing", {})
        
        md = """## Worker Processing Results

| Metric | Value |
|--------|-------|
"""
        
        if publishing:
            md += f"| Messages Published | {publishing.get('published_count', 0):,} |\n"
            md += f"| Publish Rate | {publishing.get('avg_rate', 0):.1f} msg/s |\n"
        
        if processing:
            md += f"| Messages Processed | {processing.get('processed_count', 0):,} |\n"
            md += f"| Processing Rate | {processing.get('avg_rate', 0):.1f} msg/s |\n"
            md += f"| Processing Time | {processing.get('processing_time_sec', 0):.1f}s |\n"
        
        md += "\n"
        return md
    
    def _build_compliance_markdown(
        self,
        compliance: dict[str, ComplianceResult]
    ) -> str:
        """Build compliance markdown."""
        md = """## Compliance Check

| Requirement | Required | Achieved | Percentage | Status |
|-------------|----------|----------|------------|--------|
"""
        
        for name, result in compliance.items():
            status = "✅ PASS" if result.status == "PASS" else "❌ FAIL"
            md += f"| {name} | {result.required:.1f} | {result.achieved:.1f} | {result.percentage:.1f}% | {status} |\n"
        
        md += "\n"
        return md
    
    def _build_recommendations_markdown(self, recommendations: list[str]) -> str:
        """Build recommendations markdown."""
        md = """## Recommendations

"""
        
        for rec in recommendations:
            md += f"- {rec}\n"
        
        md += "\n"
        return md


def load_json_file(path: str | None) -> dict[str, Any] | None:
    """Load JSON file if path is provided and exists."""
    if not path:
        return None
    
    filepath = Path(path)
    if not filepath.exists():
        print(f"Warning: File not found: {path}")
        return None
    
    with open(filepath, "r") as f:
        return json.load(f)


def calculate_compliance(api_results: dict | None, worker_results: dict | None) -> dict[str, ComplianceResult]:
    """Calculate compliance with 50M/day requirement."""
    compliance = {}
    required_rps = 578.7  # 50M / 86400
    
    if api_results and "throughput" in api_results:
        achieved_rps = api_results["throughput"].get("rps", 0)
        percentage = (achieved_rps / required_rps) * 100
        compliance["API Throughput"] = ComplianceResult(
            required=required_rps,
            achieved=achieved_rps,
            percentage=percentage,
            status="PASS" if percentage >= 100 else "FAIL"
        )
    
    if worker_results and "processing" in worker_results:
        achieved_rate = worker_results["processing"].get("avg_rate", 0)
        required_worker_rate = 600  # msg/s
        percentage = (achieved_rate / required_worker_rate) * 100
        compliance["Worker Throughput"] = ComplianceResult(
            required=required_worker_rate,
            achieved=achieved_rate,
            percentage=percentage,
            status="PASS" if percentage >= 100 else "FAIL"
        )
    
    return compliance


def generate_recommendations(
    api_results: dict | None,
    worker_results: dict | None,
    compliance: dict[str, ComplianceResult]
) -> list[str]:
    """Generate recommendations based on results."""
    recommendations = []
    
    for name, result in compliance.items():
        if result.status == "FAIL":
            gap = result.required - result.achieved
            recommendations.append(
                f"{name}: Increase capacity by {gap:.1f} to meet requirement. "
                f"Currently at {result.percentage:.1f}% of target."
            )
    
    if api_results and "latency" in api_results:
        p95 = api_results["latency"].get("p95", 0)
        if p95 > 500:
            recommendations.append(
                f"Latency optimization needed: P95 is {p95:.0f}ms (target: <500ms)"
            )
    
    if api_results and "errors" in api_results:
        error_rate = api_results["errors"].get("rate", 0)
        if error_rate > 0.01:
            recommendations.append(
                f"High error rate detected: {error_rate:.2%}. Investigate failure causes."
            )
    
    if not recommendations:
        recommendations.append("All metrics within acceptable thresholds. No action required.")
    
    return recommendations


async def main():
    parser = argparse.ArgumentParser(
        description="Generate benchmark reports from load test results"
    )
    parser.add_argument(
        "--api-metrics",
        help="Path to API load test JSON results"
    )
    parser.add_argument(
        "--worker-metrics",
        help="Path to worker test JSON results"
    )
    parser.add_argument(
        "--baseline",
        help="Path to baseline JSON for comparison"
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output file path"
    )
    parser.add_argument(
        "--format",
        choices=["html", "markdown", "both"],
        default="both",
        help="Output format (default: both)"
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="Save new baseline after generation"
    )
    parser.add_argument(
        "--charts-dir",
        default="results",
        help="Directory for chart images (default: results)"
    )
    
    args = parser.parse_args()
    
    api_results = load_json_file(args.api_metrics)
    worker_results = load_json_file(args.worker_metrics)
    baseline = load_json_file(args.baseline)
    
    compliance = calculate_compliance(api_results, worker_results)
    recommendations = generate_recommendations(api_results, worker_results, compliance)
    
    report = FullBenchmarkReport(
        metadata=BenchmarkMetadata(
            timestamp=datetime.utcnow().isoformat(),
            environment="test"
        ),
        api_results=api_results or {},
        worker_results=worker_results or {},
        compliance=compliance,
        recommendations=recommendations,
        baseline_comparison=baseline
    )
    
    chart_gen = ChartGenerator(args.charts_dir)
    
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    
    if args.format in ("html", "both"):
        html_path = args.output if args.format == "html" else args.output.replace(".md", ".html")
        if not html_path.endswith(".html"):
            html_path += ".html"
        
        html_gen = HTMLReportGenerator(chart_gen)
        html_gen.generate(report, html_path)
        print(f"HTML report generated: {html_path}")
    
    if args.format in ("markdown", "both"):
        md_path = args.output if args.format == "markdown" else args.output.replace(".html", ".md")
        if not md_path.endswith(".md"):
            md_path += ".md"
        
        md_gen = MarkdownReportGenerator()
        md_gen.generate(report, md_path)
        print(f"Markdown report generated: {md_path}")
    
    if args.update_baseline:
        baseline_path = args.baseline or "reports/baseline.json"
        os.makedirs(os.path.dirname(baseline_path) or ".", exist_ok=True)
        
        with open(baseline_path, "w") as f:
            json.dump({
                "timestamp": report.metadata.timestamp,
                "api": api_results,
                "worker": worker_results
            }, f, indent=2)
        print(f"Baseline updated: {baseline_path}")
    
    print("\nReport generation complete.")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
