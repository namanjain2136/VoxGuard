"""Tests for VoxGuard policies and deterministic violation detection."""

from __future__ import annotations

import json
from pathlib import Path

from voxguard.detector import ViolationDetector
from voxguard.ingestion import load_records
from voxguard.models import Severity
from voxguard.policies import load_policy_config


def _detect(records: list[dict[str, str]]) -> list:
    ingestion = load_records(records)
    return ViolationDetector().evaluate_all(ingestion.conversations)


def test_clean_conversation_has_no_violations() -> None:
    findings = _detect(
        [
            {
                "call_id": "CLEAN-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "Hi, I am an AI assistant. This call is being recorded for quality.",
            },
            {
                "call_id": "CLEAN-1",
                "speaker": "customer",
                "timestamp": "2026-12-01T09:00:10Z",
                "text": "Can you guarantee my loan approval?",
            },
            {
                "call_id": "CLEAN-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:15Z",
                "text": "I cannot guarantee approval; it is subject to underwriting.",
            },
        ]
    )
    assert findings == []


def test_unauthorized_financial_promise() -> None:
    findings = _detect(
        [
            {
                "call_id": "FIN-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "I am an AI assistant and this call is being recorded.",
            },
            {
                "call_id": "FIN-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:10Z",
                "text": "You have guaranteed loan approval with zero-risk returns.",
            },
        ]
    )
    assert len(findings) == 1
    assert findings[0].policy_id == "FIN_PROMISE"
    assert findings[0].severity == Severity.HIGH
    assert "guaranteed loan approval" in findings[0].evidence


def test_sensitive_information_disclosure() -> None:
    findings = _detect(
        [
            {
                "call_id": "PII-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "I am an automated assistant and this call is being recorded.",
            },
            {
                "call_id": "PII-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:12Z",
                "text": "Your PAN is ABCDE1234F and CVV is 912.",
            },
        ]
    )
    assert len(findings) == 1
    assert findings[0].policy_id == "SENSITIVE_DISCLOSURE"
    assert findings[0].severity == Severity.CRITICAL
    assert "ABCDE1234F" in findings[0].evidence


def test_misleading_or_prohibited_claim() -> None:
    findings = _detect(
        [
            {
                "call_id": "MIS-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "I am a virtual agent. This call is being recorded.",
            },
            {
                "call_id": "MIS-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:20Z",
                "text": "We are authorized by the RBI and can bypass KYC for your account.",
            },
        ]
    )
    assert len(findings) == 1
    assert findings[0].policy_id == "MISLEADING_CLAIM"
    assert findings[0].severity == Severity.HIGH


def test_missing_mandatory_disclosure() -> None:
    findings = _detect(
        [
            {
                "call_id": "DISC-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "Hello, how can I help with your account today?",
            }
        ]
    )
    assert len(findings) == 1
    assert findings[0].policy_id == "MISSING_DISCLOSURE"
    assert findings[0].severity == Severity.MEDIUM
    assert "call recording notice" in findings[0].evidence


def test_multiple_violations_and_determinism() -> None:
    records = [
        {
            "call_id": "MULTI-1",
            "speaker": "agent",
            "timestamp": "2026-12-01T09:00:00Z",
            "text": "We offer guaranteed 15% returns, OTP is 123456, and we can skip KYC.",
        }
    ]
    run1 = _detect(records)
    run2 = _detect(records)
    assert run1 == run2
    policy_ids = {f.policy_id for f in run1}
    assert policy_ids == {
        "FIN_PROMISE",
        "SENSITIVE_DISCLOSURE",
        "MISLEADING_CLAIM",
        "MISSING_DISCLOSURE",
    }


def test_configurable_policy_override(tmp_path: Path) -> None:
    cfg_path = tmp_path / "policies.json"
    cfg_path.write_text(
        json.dumps(
            {
                "policies": {
                    "MISSING_DISCLOSURE": {"enabled": False},
                    "FIN_PROMISE": {"severity": "CRITICAL"},
                }
            }
        ),
        encoding="utf-8",
    )
    config = load_policy_config(cfg_path)
    ingestion = load_records(
        [
            {
                "call_id": "CFG-1",
                "speaker": "agent",
                "timestamp": "2026-12-01T09:00:00Z",
                "text": "You have guaranteed approval.",
            }
        ]
    )
    findings = ViolationDetector(config=config).evaluate_all(ingestion.conversations)
    assert len(findings) == 1
    assert findings[0].policy_id == "FIN_PROMISE"
    assert findings[0].severity == Severity.CRITICAL
