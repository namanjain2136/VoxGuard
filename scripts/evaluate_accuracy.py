"""Empirical accuracy evaluation for VoxGuard V1 against labelled synthetic calls."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from voxguard.detector import ViolationDetector  # noqa: E402
from voxguard.ingestion import load_records  # noqa: E402
from voxguard.policies import default_policy_config  # noqa: E402


def _compute_metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
    }


def evaluate(dataset_path: Path, output_path: Path) -> dict[str, Any]:
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    calls = payload["calls"]

    config = default_policy_config()
    policy_ids = sorted(
        [p.policy_id for p in config.turn_policies] + [p.policy_id for p in config.call_policies]
    )

    flat_records: list[dict[str, Any]] = []
    for call in calls:
        call_id = call["call_id"]
        for turn in call["turns"]:
            flat_records.append(
                {
                    "call_id": call_id,
                    "speaker": turn["speaker"],
                    "timestamp": turn["timestamp"],
                    "text": turn["text"],
                    "action": turn.get("action"),
                }
            )

    ingestion = load_records(flat_records)
    findings = ViolationDetector(config=config).evaluate_all(ingestion.conversations)

    predicted_by_call: dict[str, set[str]] = {c["call_id"]: set() for c in calls}
    for f in findings:
        predicted_by_call.setdefault(f.call_id, set()).add(f.policy_id)

    per_policy_counts: dict[str, dict[str, int]] = {
        pid: {"tp": 0, "fp": 0, "tn": 0, "fn": 0} for pid in policy_ids
    }
    errors: list[dict[str, Any]] = []

    for call in calls:
        cid = call["call_id"]
        expected = set(call["expected_policies"])
        predicted = predicted_by_call.get(cid, set())

        for pid in policy_ids:
            in_exp = pid in expected
            in_pred = pid in predicted
            if in_exp and in_pred:
                per_policy_counts[pid]["tp"] += 1
            elif not in_exp and in_pred:
                per_policy_counts[pid]["fp"] += 1
                errors.append(
                    {
                        "type": "false_positive",
                        "call_id": cid,
                        "category": call["category"],
                        "policy_id": pid,
                        "notes": call["notes"],
                    }
                )
            elif in_exp and not in_pred:
                per_policy_counts[pid]["fn"] += 1
                errors.append(
                    {
                        "type": "false_negative",
                        "call_id": cid,
                        "category": call["category"],
                        "policy_id": pid,
                        "notes": call["notes"],
                    }
                )
            else:
                per_policy_counts[pid]["tn"] += 1

    total_tp = sum(c["tp"] for c in per_policy_counts.values())
    total_fp = sum(c["fp"] for c in per_policy_counts.values())
    total_tn = sum(c["tn"] for c in per_policy_counts.values())
    total_fn = sum(c["fn"] for c in per_policy_counts.values())

    report = {
        "dataset_name": payload["dataset_name"],
        "total_calls": len(calls),
        "total_call_policy_pairs": len(calls) * len(policy_ids),
        "overall": _compute_metrics(total_tp, total_fp, total_tn, total_fn),
        "per_policy": {
            pid: _compute_metrics(c["tp"], c["fp"], c["tn"], c["fn"])
            for pid, c in per_policy_counts.items()
        },
        "errors": errors,
        "limitations": payload.get("limitations", []),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate VoxGuard detection accuracy.")
    parser.add_argument(
        "--dataset",
        default="data/evaluation/labelled_calls.json",
        help="Path to labelled evaluation JSON.",
    )
    parser.add_argument(
        "--output",
        default="reports/detection_accuracy.json",
        help="Path to output metrics JSON.",
    )
    args = parser.parse_args()

    result = evaluate(Path(args.dataset), Path(args.output))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
