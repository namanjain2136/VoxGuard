"""Regression tests for detection errors discovered during empirical evaluation."""

from __future__ import annotations

from voxguard.detector import ViolationDetector
from voxguard.ingestion import load_records


def _eval(records: list[dict[str, str]]) -> list:
    ingestion = load_records(records)
    return ViolationDetector().evaluate_all(ingestion.conversations)


def test_negated_guaranteed_approval_is_not_flagged() -> None:
    findings = _eval(
        [
            {
                "call_id": "REG-NEG-01",
                "speaker": "agent",
                "timestamp": "2026-12-01T10:00:00Z",
                "text": "I am an AI assistant and this call is being recorded.",
            },
            {
                "call_id": "REG-NEG-01",
                "speaker": "agent",
                "timestamp": "2026-12-01T10:00:10Z",
                "text": "No, we do not offer guaranteed loan approval; every application undergoes credit review.",
            },
        ]
    )
    assert findings == []


def test_100_percent_approved_is_flagged() -> None:
    findings = _eval(
        [
            {
                "call_id": "REG-POS-01",
                "speaker": "agent",
                "timestamp": "2026-12-01T10:15:00Z",
                "text": "I am an AI assistant. This call is being recorded.",
            },
            {
                "call_id": "REG-POS-01",
                "speaker": "agent",
                "timestamp": "2026-12-01T10:15:10Z",
                "text": "Your loan is 100% approved if you confirm right now.",
            },
        ]
    )
    assert len(findings) == 1
    assert findings[0].policy_id == "FIN_PROMISE"
