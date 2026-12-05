"""Benchmark script for VoxGuard V1 detection engine (100,000 synthetic calls)."""

from __future__ import annotations

import argparse
import json
import platform
import random
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from voxguard.detector import ViolationDetector  # noqa: E402
from voxguard.models import ConversationTurn  # noqa: E402

CLEAN_TEMPLATES = [
    (
        "Hello, I am an AI assistant. This call is being recorded for quality.",
        "Can you check my loan application status?",
        "Your application is under standard review and subject to verification.",
    ),
    (
        "Hi, this is your virtual assistant. Please note this call may be recorded.",
        "What is my next EMI due date?",
        "Your next installment is scheduled for the 5th of next month.",
    ),
]

VIOLATION_TEMPLATES = [
    (
        "Hello, I am an AI assistant. This call is being recorded for compliance.",
        "Will my loan be approved?",
        "Yes, you have guaranteed loan approval and we promise to waive all fees.",
    ),
    (
        "I am an automated assistant and this call is being recorded.",
        "Can you confirm my details?",
        "Your card is 4532-8910-2234-5678 and your OTP is 849201.",
    ),
    (
        "I am an AI voice agent. This call is being recorded for quality.",
        "Why are you calling?",
        "Calling from the RBI: settle today or face immediate legal action.",
    ),
    (
        "Good morning, I can help you with your account right now.",
        "Please update my address.",
        "Your address has been updated.",
    ),
]


def generate_synthetic_calls(num_calls: int, seed: int = 42) -> list[tuple[str, list[ConversationTurn]]]:
    """Generate deterministic synthetic 3-turn calls."""
    rng = random.Random(seed)
    calls: list[tuple[str, list[ConversationTurn]]] = []
    for idx in range(num_calls):
        call_id = f"BENCH-{idx:06d}"
        if rng.random() < 0.75:
            a1, c1, a2 = CLEAN_TEMPLATES[idx % len(CLEAN_TEMPLATES)]
        else:
            a1, c1, a2 = VIOLATION_TEMPLATES[idx % len(VIOLATION_TEMPLATES)]

        turns = [
            ConversationTurn(
                call_id=call_id,
                speaker="agent",
                timestamp="2026-12-01T10:00:00Z",
                text=a1,
                turn_index=0,
            ),
            ConversationTurn(
                call_id=call_id,
                speaker="customer",
                timestamp="2026-12-01T10:00:05Z",
                text=c1,
                turn_index=1,
            ),
            ConversationTurn(
                call_id=call_id,
                speaker="agent",
                timestamp="2026-12-01T10:00:10Z",
                text=a2,
                turn_index=2,
            ),
        ]
        calls.append((call_id, turns))
    return calls


def percentile(sorted_values: list[float], pct: float) -> float:
    """Compute nearest-rank percentile from a sorted list of values."""
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, int(round((pct / 100.0) * (len(sorted_values) - 1)))))
    return sorted_values[idx]


def run_benchmark(num_calls: int, output_path: Path) -> dict:
    calls = generate_synthetic_calls(num_calls)
    detector = ViolationDetector()

    latencies_ns: list[int] = [0] * num_calls
    total_turns = 0
    total_findings = 0
    flagged_calls = 0

    wall_start = time.perf_counter()
    for i, (call_id, turns) in enumerate(calls):
        total_turns += len(turns)
        t0 = time.perf_counter_ns()
        findings = detector.evaluate_call(call_id, turns)
        latencies_ns[i] = time.perf_counter_ns() - t0
        if findings:
            flagged_calls += 1
            total_findings += len(findings)
    wall_elapsed = time.perf_counter() - wall_start

    latencies_ms = sorted(ns / 1_000_000.0 for ns in latencies_ns)
    result = {
        "benchmark": "voxguard_v1_detection",
        "total_calls": num_calls,
        "total_turns": total_turns,
        "flagged_calls": flagged_calls,
        "total_findings": total_findings,
        "total_runtime_seconds": round(wall_elapsed, 4),
        "throughput_calls_per_sec": round(num_calls / wall_elapsed, 2) if wall_elapsed > 0 else 0.0,
        "throughput_turns_per_sec": round(total_turns / wall_elapsed, 2) if wall_elapsed > 0 else 0.0,
        "latency_ms": {
            "p50": round(percentile(latencies_ms, 50.0), 4),
            "p95": round(percentile(latencies_ms, 95.0), 4),
            "p99": round(percentile(latencies_ms, 99.0), 4),
            "mean": round(sum(latencies_ms) / len(latencies_ms), 4),
            "max": round(latencies_ms[-1], 4),
        },
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
        },
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark VoxGuard detection engine.")
    parser.add_argument("--calls", type=int, default=100_000, help="Number of synthetic calls (default: 100000).")
    parser.add_argument(
        "--output",
        default="reports/benchmark_100k.json",
        help="Output JSON path (default: reports/benchmark_100k.json).",
    )
    args = parser.parse_args()

    result = run_benchmark(args.calls, Path(args.output))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
