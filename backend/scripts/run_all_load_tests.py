#!/usr/bin/env python3
"""Master script to run all load tests sequentially.

Usage:
    LOAD_TEST_ENVIRONMENT=true python scripts/run_all_load_tests.py
"""

import argparse
import asyncio
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from lib.safety import SafetyGuard


def run_command(cmd: list[str], description: str) -> tuple[int, str]:
    """Run a command and return exit code and output."""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {' '.join(cmd)}")
    print('='*60)
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    
    return result.returncode, result.stdout + result.stderr


def main():
    parser = argparse.ArgumentParser(
        description="Run all SmartPrice load tests"
    )
    parser.add_argument(
        "--products",
        type=int,
        default=10000,
        help="Number of products to generate (default: 10000)"
    )
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="Skip seed data generation"
    )
    parser.add_argument(
        "--api-duration",
        type=int,
        default=300,
        help="API test duration in seconds (default: 300)"
    )
    parser.add_argument(
        "--worker-messages",
        type=int,
        default=100000,
        help="Number of messages for worker test (default: 100000)"
    )
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="API base URL (default: http://localhost:8000)"
    )
    parser.add_argument(
        "--output-dir",
        default="results",
        help="Output directory for results (default: results)"
    )
    
    args = parser.parse_args()
    
    SafetyGuard.check()
    
    print("\n" + "="*60)
    print("SmartPrice Load Test Suite")
    print("="*60)
    print(f"Started at: {datetime.now().isoformat()}")
    print(f"Output directory: {args.output_dir}")
    
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    
    results = {
        "timestamp": datetime.now().isoformat(),
        "phases": {}
    }
    
    # Phase 1: Seed Data
    if not args.skip_seed:
        print("\n[Phase 1/4] Generating seed data...")
        exit_code, output = run_command(
            [
                sys.executable, "scripts/generate_seed_data.py",
                "--products", str(args.products),
                "--batch-size", "1000"
            ],
            "Seed Data Generation"
        )
        results["phases"]["seed"] = {
            "success": exit_code == 0,
            "exit_code": exit_code
        }
        
        if exit_code != 0:
            print("❌ Seed data generation failed!")
            return 1
        print("✅ Seed data generation completed")
    else:
        print("\n[Phase 1/4] Skipping seed data generation")
        results["phases"]["seed"] = {"skipped": True}
    
    # Phase 2: API Load Test
    print("\n[Phase 2/4] Running API load test...")
    api_results_file = f"{args.output_dir}/api_sustained.json"
    exit_code, output = run_command(
        [
            sys.executable, "scripts/load_test_api.py",
            "--scenario", "sustained",
            "--rps", "578",
            "--duration", str(args.api_duration),
            "--base-url", args.base_url,
            "--api-key", "test-key-001",
            "--output", api_results_file
        ],
        "API Load Test"
    )
    results["phases"]["api"] = {
        "success": exit_code == 0,
        "exit_code": exit_code,
        "output_file": api_results_file
    }
    
    if exit_code == 0:
        print("✅ API load test completed")
    else:
        print("⚠️ API load test had issues (continuing...)")
    
    # Phase 3: Worker Load Test
    print("\n[Phase 3/4] Running worker load test...")
    worker_results_file = f"{args.output_dir}/worker.json"
    exit_code, output = run_command(
        [
            sys.executable, "scripts/load_test_worker.py",
            "--messages", str(args.worker_messages),
            "--batch-size", "100",
            "--monitor-timeout", "300",
            "--validate-integrity",
            "--redis-url", "redis://localhost:6379",
            "--output", worker_results_file
        ],
        "Worker Load Test"
    )
    results["phases"]["worker"] = {
        "success": exit_code == 0,
        "exit_code": exit_code,
        "output_file": worker_results_file
    }
    
    if exit_code == 0:
        print("✅ Worker load test completed")
    else:
        print("⚠️ Worker load test had issues (continuing...)")
    
    # Phase 4: Generate Report
    print("\n[Phase 4/4] Generating benchmark report...")
    report_html = f"{args.output_dir}/benchmark_report.html"
    report_md = f"{args.output_dir}/benchmark_report.md"
    
    cmd = [
        sys.executable, "scripts/benchmark_report.py",
        "--output", report_html,
        "--format", "both"
    ]
    
    if Path(api_results_file).exists():
        cmd.extend(["--api-metrics", api_results_file])
    if Path(worker_results_file).exists():
        cmd.extend(["--worker-metrics", worker_results_file])
    
    exit_code, output = run_command(cmd, "Report Generation")
    results["phases"]["report"] = {
        "success": exit_code == 0,
        "exit_code": exit_code,
        "html_file": report_html,
        "markdown_file": report_md
    }
    
    if exit_code == 0:
        print("✅ Report generation completed")
    else:
        print("⚠️ Report generation had issues")
    
    # Save summary
    summary_file = f"{args.output_dir}/summary.json"
    with open(summary_file, "w") as f:
        json.dump(results, f, indent=2)
    
    # Final summary
    print("\n" + "="*60)
    print("LOAD TEST SUITE COMPLETE")
    print("="*60)
    print(f"\nResults saved to: {args.output_dir}/")
    print(f"  - HTML Report: {report_html}")
    print(f"  - Markdown Report: {report_md}")
    print(f"  - Summary: {summary_file}")
    
    all_passed = all(
        p.get("success", False) or p.get("skipped", False)
        for p in results["phases"].values()
    )
    
    if all_passed:
        print("\n✅ All phases completed successfully!")
        return 0
    else:
        print("\n⚠️ Some phases had issues. Check logs above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
