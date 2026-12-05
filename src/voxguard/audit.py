"""Audit report generation and JSON/CSV export for VoxGuard V1."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from voxguard.detector import ViolationDetector
from voxguard.models import AuditReport, IngestionResult, Severity, ViolationFinding
from voxguard.policies import PolicyConfig


def build_audit_report(
    ingestion: IngestionResult,
    findings: list[ViolationFinding],
) -> AuditReport:
    """Aggregate ingestion stats and violation findings into an AuditReport."""
    total_calls = len(ingestion.conversations)
    flagged_call_ids = {f.call_id for f in findings}
    flagged_calls = len(flagged_call_ids)
    clean_calls = total_calls - flagged_calls

    sev_counts = Counter(f.severity.value for f in findings)
    ordered_sev = {sev.value: sev_counts.get(sev.value, 0) for sev in Severity}

    policy_counts = Counter(f.policy_id for f in findings)
    ordered_policy = dict(sorted(policy_counts.items()))

    return AuditReport(
        total_calls=total_calls,
        flagged_calls=flagged_calls,
        clean_calls=clean_calls,
        total_records=ingestion.total_records,
        valid_records=ingestion.valid_records,
        malformed_count=len(ingestion.malformed_records),
        total_violations=len(findings),
        violations_by_severity=ordered_sev,
        violations_by_policy=ordered_policy,
        findings=findings,
        malformed_records=ingestion.malformed_records,
    )


def run_audit(
    ingestion: IngestionResult,
    config: PolicyConfig | None = None,
) -> AuditReport:
    """Run policy detection on ingested conversations and build an AuditReport."""
    detector = ViolationDetector(config=config)
    findings = detector.evaluate_all(ingestion.conversations)
    return build_audit_report(ingestion, findings)


def export_json(report: AuditReport, output_path: str | Path) -> Path:
    """Export the full AuditReport to a JSON file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return path


def export_csv(report: AuditReport, output_path: str | Path) -> Path:
    """Export violation findings to a CSV file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "call_id",
        "policy_id",
        "policy_name",
        "severity",
        "speaker",
        "timestamp",
        "evidence",
        "explanation",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for finding in report.findings:
            writer.writerow(finding.to_dict())
    return path
