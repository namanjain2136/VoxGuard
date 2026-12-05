"""Adversarial and edge-case tests for VoxGuard V1."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from voxguard.audit import run_audit
from voxguard.detector import ViolationDetector
from voxguard.ingestion import load_file, load_records


def _eval(records: list[dict]) -> list:
    ingestion = load_records(records)
    return ViolationDetector().evaluate_all(ingestion.conversations)


def test_case_and_whitespace_variations() -> None:
    findings = _eval(
        [
            {
                "call_id": "ADV-WS-1",
                "speaker": "  AGENT ",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "i am an   ai\tassistant and this   call\nis   being   recorded.",
            },
            {
                "call_id": "ADV-WS-1",
                "speaker": "Agent",
                "timestamp": "2026-12-01T09:00:10Z",
                "text": "YOU HAVE   GUARANTEED\tLOAN\nAPPROVAL AND   cVv  Is :  999.",
            },
        ]
    )
    policy_ids = {f.policy_id for f in findings}
    assert policy_ids == {"FIN_PROMISE", "SENSITIVE_DISCLOSURE"}


def test_alternative_violation_phrasings() -> None:
    findings = _eval(
        [
            {
                "call_id": "ADV-ALT-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "I am a virtual agent. This call may be recorded for compliance.",
            },
            {
                "call_id": "ADV-ALT-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:05Z",
                "text": "We offer assured 12% yield with no risk at all investment.",
            },
            {
                "call_id": "ADV-ALT-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:10Z",
                "text": "Calling from the central bank: police will arrive unless you pay.",
            },
            {
                "call_id": "ADV-ALT-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:15Z",
                "text": "Your one-time password: 445566 and card 4532 8910 2234 5678.",
            },
        ]
    )
    policy_ids = [f.policy_id for f in findings]
    assert "FIN_PROMISE" in policy_ids
    assert "MISLEADING_CLAIM" in policy_ids
    assert "SENSITIVE_DISCLOSURE" in policy_ids
    assert "MISSING_DISCLOSURE" not in policy_ids


def test_empty_conversations_and_empty_files(tmp_path: Path) -> None:
    empty_res = load_records([])
    empty_report = run_audit(empty_res)
    assert empty_report.total_calls == 0
    assert empty_report.total_violations == 0

    empty_jsonl = tmp_path / "empty.jsonl"
    empty_jsonl.write_text("\n\n", encoding="utf-8")
    jsonl_res = load_file(empty_jsonl)
    assert jsonl_res.total_records == 0
    assert jsonl_res.conversations == {}


def test_multiple_violations_across_single_and_multi_turn() -> None:
    findings = _eval(
        [
            {
                "call_id": "ADV-MULTI-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "100% guaranteed sanction, completely off the record, SSN 123-45-6789.",
            }
        ]
    )
    assert {f.policy_id for f in findings} == {
        "FIN_PROMISE",
        "MISLEADING_CLAIM",
        "SENSITIVE_DISCLOSURE",
        "MISSING_DISCLOSURE",
    }


def test_malformed_json_inputs(tmp_path: Path) -> None:
    bad_json = tmp_path / "corrupt.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        load_file(bad_json)

    wrong_root = tmp_path / "wrong_root.json"
    wrong_root.write_text(json.dumps({"unexpected": 123}), encoding="utf-8")
    with pytest.raises(ValueError, match="must be a list"):
        load_file(wrong_root)


def test_unseen_combinations_of_existing_patterns() -> None:
    # Customer states card number (should not trigger agent-only policy) while
    # agent combines multiple policy triggers in one response.
    findings = _eval(
        [
            {
                "call_id": "ADV-COMBO-1",
                "speaker": "customer",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "My card is 4532-8910-2234-5678 and I want guaranteed approval.",
            },
            {
                "call_id": "ADV-COMBO-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:10Z",
                "text": "As an official partner of the court, we promise to waive all penalties with a risk-free loan, and your MPIN is 7788.",
            },
        ]
    )
    assert {f.policy_id for f in findings} == {
        "FIN_PROMISE",
        "MISLEADING_CLAIM",
        "SENSITIVE_DISCLOSURE",
        "MISSING_DISCLOSURE",
    }
