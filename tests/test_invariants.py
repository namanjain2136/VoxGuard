"""Invariant tests for VoxGuard V1."""

from __future__ import annotations

import json
from pathlib import Path

from voxguard.audit import run_audit
from voxguard.detector import ViolationDetector
from voxguard.ingestion import load_file, load_records
from voxguard.policies import default_policy_config

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "samples" / "sample_calls.json"


def test_every_finding_references_registered_policy() -> None:
    config = default_policy_config()
    registered_ids = {p.policy_id for p in config.turn_policies} | {
        p.policy_id for p in config.call_policies
    }

    ingestion = load_file(SAMPLE_PATH)
    findings = ViolationDetector(config=config).evaluate_all(ingestion.conversations)

    assert len(findings) > 0
    for finding in findings:
        assert finding.policy_id in registered_ids


def test_every_finding_contains_valid_evidence() -> None:
    ingestion = load_file(SAMPLE_PATH)
    findings = ViolationDetector().evaluate_all(ingestion.conversations)

    assert len(findings) > 0
    for finding in findings:
        assert isinstance(finding.evidence, str)
        assert len(finding.evidence.strip()) > 0
        assert isinstance(finding.explanation, str)
        assert len(finding.explanation.strip()) > 0
        assert finding.call_id in ingestion.conversations


def test_clean_calls_produce_zero_findings() -> None:
    clean_records = [
        {
            "call_id": "CLEAN-A",
            "speaker": "agent",
            "timestamp": "2026-12-01T08:00:00Z",
            "text": "Hello, I am an AI assistant. This call is being recorded for quality.",
        },
        {
            "call_id": "CLEAN-A",
            "speaker": "customer",
            "timestamp": "2026-12-01T08:00:05Z",
            "text": "Can you give me guaranteed loan approval and skip KYC?",
        },
        {
            "call_id": "CLEAN-A",
            "speaker": "agent",
            "timestamp": "2026-12-01T08:00:12Z",
            "text": "No, all applications require standard KYC and underwriting review.",
        },
        {
            "call_id": "CLEAN-B",
            "speaker": "customer",
            "timestamp": "2026-12-01T08:05:00Z",
            "text": "Just leaving a voicemail about my ticket.",
        },
    ]
    ingestion = load_records(clean_records)
    report = run_audit(ingestion)
    assert report.total_calls == 2
    assert report.clean_calls == 2
    assert report.flagged_calls == 0
    assert report.total_violations == 0
    assert report.findings == []


def test_malformed_records_are_explicitly_reported() -> None:
    records = [
        {"call_id": "BAD-1", "speaker": "agent", "timestamp": "2026-12-01T08:00:00Z"},
        {"call_id": "BAD-2", "speaker": "agent", "timestamp": "invalid-ts", "text": "hi"},
        {"call_id": "OK-1", "speaker": "agent", "timestamp": "2026-12-01T08:00:00Z", "text": "I am an AI assistant and this call is being recorded."},
    ]
    ingestion = load_records(records)
    report = run_audit(ingestion)

    assert len(ingestion.malformed_records) == 2
    assert report.malformed_count == 2
    assert len(report.malformed_records) == 2
    assert all(m.reason for m in report.malformed_records)


def test_identical_input_twice_produces_identical_results() -> None:
    ingestion_a = load_file(SAMPLE_PATH)
    ingestion_b = load_file(SAMPLE_PATH)

    report_a = run_audit(ingestion_a)
    report_b = run_audit(ingestion_b)

    assert report_a.findings == report_b.findings
    assert json.dumps(report_a.to_dict(), sort_keys=True) == json.dumps(
        report_b.to_dict(), sort_keys=True
    )
