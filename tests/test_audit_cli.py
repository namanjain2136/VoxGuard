"""Tests for audit report export and CLI execution."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from voxguard.cli import main


def test_cli_end_to_end_exports_json_and_csv(tmp_path: Path) -> None:
    sample_input = Path(__file__).resolve().parents[1] / "data" / "samples" / "sample_calls.json"
    out_dir = tmp_path / "reports"

    exit_code = main(["--input", str(sample_input), "--output-dir", str(out_dir)])
    assert exit_code == 0

    json_path = out_dir / "audit_report.json"
    csv_path = out_dir / "audit_findings.csv"
    assert json_path.exists()
    assert csv_path.exists()

    report_data = json.loads(json_path.read_text(encoding="utf-8"))
    summary = report_data["summary"]
    assert summary["total_calls"] == 6
    assert summary["clean_calls"] == 1
    assert summary["flagged_calls"] == 5
    assert summary["malformed_count"] == 1
    assert summary["total_violations"] == len(report_data["findings"])
    assert summary["total_violations"] >= 6

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == summary["total_violations"]
    assert set(rows[0].keys()) == {
        "call_id",
        "policy_id",
        "policy_name",
        "severity",
        "speaker",
        "timestamp",
        "evidence",
        "explanation",
    }


def test_cli_missing_input_returns_nonzero(tmp_path: Path) -> None:
    exit_code = main(["--input", str(tmp_path / "missing.json"), "--output-dir", str(tmp_path)])
    assert exit_code == 1
