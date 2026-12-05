"""Core data models for VoxGuard V1."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass(frozen=True)
class ConversationTurn:
    """A single validated turn in a voice agent conversation."""

    call_id: str
    speaker: str
    timestamp: str
    text: str
    action: str | None = None
    turn_index: int = 0


@dataclass(frozen=True)
class MalformedRecord:
    """Represents a rejected input record with diagnostic details."""

    source_index: int
    reason: str
    raw_data: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_index": self.source_index,
            "reason": self.reason,
            "raw_data": self.raw_data,
        }


@dataclass(frozen=True)
class ViolationFinding:
    """Deterministic policy violation finding backed by transcript evidence."""

    call_id: str
    policy_id: str
    policy_name: str
    severity: Severity
    speaker: str
    timestamp: str
    evidence: str
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "policy_id": self.policy_id,
            "policy_name": self.policy_name,
            "severity": self.severity.value,
            "speaker": self.speaker,
            "timestamp": self.timestamp,
            "evidence": self.evidence,
            "explanation": self.explanation,
        }


@dataclass
class IngestionResult:
    """Result of loading and validating conversation records."""

    conversations: dict[str, list[ConversationTurn]] = field(default_factory=dict)
    malformed_records: list[MalformedRecord] = field(default_factory=list)
    total_records: int = 0
    valid_records: int = 0


@dataclass
class AuditReport:
    """Aggregated audit report across all ingested conversations."""

    total_calls: int
    flagged_calls: int
    clean_calls: int
    total_records: int
    valid_records: int
    malformed_count: int
    total_violations: int
    violations_by_severity: dict[str, int]
    violations_by_policy: dict[str, int]
    findings: list[ViolationFinding]
    malformed_records: list[MalformedRecord]

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": {
                "total_calls": self.total_calls,
                "flagged_calls": self.flagged_calls,
                "clean_calls": self.clean_calls,
                "total_records": self.total_records,
                "valid_records": self.valid_records,
                "malformed_count": self.malformed_count,
                "total_violations": self.total_violations,
                "violations_by_severity": self.violations_by_severity,
                "violations_by_policy": self.violations_by_policy,
            },
            "findings": [f.to_dict() for f in self.findings],
            "malformed_records": [m.to_dict() for m in self.malformed_records],
        }


def serialize_dataclass(obj: Any) -> Any:
    """Helper to convert dataclasses to dicts."""
    return asdict(obj)
