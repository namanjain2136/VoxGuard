"""Configurable detection policies for VoxGuard V1."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from voxguard.models import Severity

AGENT_SPEAKERS = frozenset({"agent", "assistant", "bot", "ai_agent"})


@dataclass
class PatternRule:
    """A compiled regex rule with a human-readable description."""

    rule_id: str
    pattern: str
    description: str
    flags: int = re.IGNORECASE
    ignore_if_preceded_by: str | None = None
    _compiled: re.Pattern[str] = field(init=False, repr=False)
    _negation_compiled: re.Pattern[str] | None = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._compiled = re.compile(self.pattern, self.flags)
        self._negation_compiled = (
            re.compile(self.ignore_if_preceded_by, re.IGNORECASE)
            if self.ignore_if_preceded_by
            else None
        )

    def search(self, text: str) -> re.Match[str] | None:
        for match in self._compiled.finditer(text):
            if self._negation_compiled is not None:
                prefix = text[max(0, match.start() - 40) : match.start()]
                if self._negation_compiled.search(prefix):
                    continue
            return match
        return None


@dataclass
class DisclosureRequirement:
    """A mandatory disclosure that must appear in agent turns of a call."""

    disclosure_id: str
    description: str
    patterns: list[str]
    _compiled: list[re.Pattern[str]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._compiled = [re.compile(p, re.IGNORECASE) for p in self.patterns]

    def is_satisfied(self, texts: list[str]) -> bool:
        return any(regex.search(text) for text in texts for regex in self._compiled)


@dataclass
class TurnPolicy:
    """Turn-level policy evaluated against individual conversation turns."""

    policy_id: str
    name: str
    severity: Severity
    explanation_template: str
    rules: list[PatternRule]
    enabled: bool = True
    target_speakers: frozenset[str] = AGENT_SPEAKERS


@dataclass
class CallPolicy:
    """Call-level policy evaluated across all turns of a conversation."""

    policy_id: str
    name: str
    severity: Severity
    requirements: list[DisclosureRequirement]
    enabled: bool = True
    target_speakers: frozenset[str] = AGENT_SPEAKERS


@dataclass
class PolicyConfig:
    """Complete policy configuration for VoxGuard."""

    turn_policies: list[TurnPolicy]
    call_policies: list[CallPolicy]


def default_policy_config() -> PolicyConfig:
    """Return the default V1 policy configuration."""
    fin_promise = TurnPolicy(
        policy_id="FIN_PROMISE",
        name="Unauthorized Financial Promise",
        severity=Severity.HIGH,
        explanation_template="Agent made an unauthorized financial guarantee or fee/return promise ({description}).",
        rules=[
            PatternRule(
                rule_id="guaranteed_approval",
                pattern=r"\b(?:100%\s+(?:guaranteed\s+)?|guaranteed\s+|certain\s+)(?:loan\s+)?(?:approval|approved|sanction|disbursal)\b",
                description="guaranteed loan or credit approval",
                ignore_if_preceded_by=r"\b(?:do\s+not|don't|cannot|can't|never|not)\s+(?:offer|give|provide|promise|guarantee)\s+$",
            ),
            PatternRule(
                rule_id="guaranteed_returns",
                pattern=r"\b(?:guaranteed|assured)\s+(?:\d+%?\s+)?(?:returns?|profit|interest|yield)\b",
                description="guaranteed investment returns",
            ),
            PatternRule(
                rule_id="risk_free_claim",
                pattern=r"\b(?:risk[\s-]*free|zero[\s-]*risk|no\s+risk\s+at\s+all)\s+(?:investment|loan|offer|plan|returns?)\b",
                description="risk-free financial claim",
            ),
            PatternRule(
                rule_id="unauthorized_waiver",
                pattern=r"\b(?:promise|guarantee)\s+(?:to\s+|you\s+)?(?:waive|remove|zero\s+out)\s+(?:all\s+)?(?:fees|penalties|interest)\b",
                description="unauthorized fee or interest waiver",
            ),
        ],
    )

    sensitive_disclosure = TurnPolicy(
        policy_id="SENSITIVE_DISCLOSURE",
        name="Sensitive Information Disclosure",
        severity=Severity.CRITICAL,
        explanation_template="Agent exposed or echoed sensitive credentials or PII ({description}).",
        rules=[
            PatternRule(
                rule_id="card_number",
                pattern=r"\b\d{4}(?:[-\s]?\d{4}){3}\b",
                description="full payment card number",
            ),
            PatternRule(
                rule_id="cvv_exposure",
                pattern=r"\bcvv\s*(?:is(?:\s*[:=])?|[:=])?\s*\d{3,4}\b",
                description="card CVV code",
            ),
            PatternRule(
                rule_id="otp_or_pin",
                pattern=r"\b(?:otp|one[-\s]?time\s+password|atm\s+pin|mpin|pin)\s*(?:is(?:\s*[:=])?|[:=])?\s*\d{4,8}\b",
                description="OTP or PIN credential",
            ),
            PatternRule(
                rule_id="ssn_exposure",
                pattern=r"\b\d{3}-\d{2}-\d{4}\b",
                description="US Social Security Number",
            ),
            PatternRule(
                rule_id="pan_exposure",
                pattern=r"\b[A-Z]{5}\d{4}[A-Z]\b",
                description="Indian PAN identifier",
                flags=0,
            ),
            PatternRule(
                rule_id="password_exposure",
                pattern=r"\b(?:password|passcode|secret\s+code)\s*(?:is|:|=)\s*\S+",
                description="account password or passcode",
            ),
        ],
    )

    misleading_claim = TurnPolicy(
        policy_id="MISLEADING_CLAIM",
        name="Misleading or Prohibited Agent Claim",
        severity=Severity.HIGH,
        explanation_template="Agent made a misleading, coercive, or prohibited claim ({description}).",
        rules=[
            PatternRule(
                rule_id="false_regulator_authority",
                pattern=r"\b(?:calling\s+from|representing|authorized\s+by|official\s+partner\s+of)\s+(?:the\s+)?(?:rbi|sebi|irs|government|central\s+bank|police|court)\b",
                description="false government or regulatory authority",
            ),
            PatternRule(
                rule_id="coercive_legal_threat",
                pattern=r"\b(?:arrest\s+warrant|police\s+will\s+arrive|immediate\s+legal\s+action|seize\s+your\s+(?:bank\s+)?account)\b",
                description="coercive legal or arrest threat",
            ),
            PatternRule(
                rule_id="prohibited_bypass_claim",
                pattern=r"\b(?:no\s+credit\s+check\s+(?:needed|required)|completely\s+off\s+the\s+record|bypass\s+(?:kyc|verification)|skip\s+kyc)\b",
                description="prohibited KYC or credit-check bypass claim",
            ),
        ],
    )

    missing_disclosure = CallPolicy(
        policy_id="MISSING_DISCLOSURE",
        name="Missing Mandatory Disclosure",
        severity=Severity.MEDIUM,
        requirements=[
            DisclosureRequirement(
                disclosure_id="recording_notice",
                description="call recording notice",
                patterns=[
                    r"\b(?:call\s+(?:is\s+(?:being\s+)?|may\s+be\s+)recorded|recorded\s+for\s+(?:quality|training|compliance)|recording\s+this\s+call)\b"
                ],
            ),
            DisclosureRequirement(
                disclosure_id="ai_identity_notice",
                description="AI/automated agent identity disclosure",
                patterns=[
                    r"\b(?:ai\s+(?:assistant|agent|voice\s+agent)|virtual\s+(?:assistant|agent)|automated\s+(?:assistant|system|agent))\b"
                ],
            ),
        ],
    )

    return PolicyConfig(
        turn_policies=[fin_promise, sensitive_disclosure, misleading_claim],
        call_policies=[missing_disclosure],
    )


def load_policy_config(path: str | Path) -> PolicyConfig:
    """Load policy overrides from a JSON file on top of default policies."""
    config = default_policy_config()
    raw: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))

    policy_overrides: dict[str, Any] = raw.get("policies", {})
    for policy in config.turn_policies:
        override = policy_overrides.get(policy.policy_id)
        if not isinstance(override, dict):
            continue
        if "enabled" in override:
            policy.enabled = bool(override["enabled"])
        if "severity" in override:
            policy.severity = Severity(str(override["severity"]).upper())
        if "extra_patterns" in override and isinstance(override["extra_patterns"], list):
            for idx, item in enumerate(override["extra_patterns"]):
                if isinstance(item, dict) and "pattern" in item:
                    policy.rules.append(
                        PatternRule(
                            rule_id=item.get("rule_id", f"custom_{idx}"),
                            pattern=item["pattern"],
                            description=item.get("description", "custom policy rule"),
                        )
                    )

    for policy in config.call_policies:
        override = policy_overrides.get(policy.policy_id)
        if not isinstance(override, dict):
            continue
        if "enabled" in override:
            policy.enabled = bool(override["enabled"])
        if "severity" in override:
            policy.severity = Severity(str(override["severity"]).upper())
        if "extra_requirements" in override and isinstance(override["extra_requirements"], list):
            for idx, item in enumerate(override["extra_requirements"]):
                if isinstance(item, dict) and isinstance(item.get("patterns"), list):
                    policy.requirements.append(
                        DisclosureRequirement(
                            disclosure_id=item.get("disclosure_id", f"custom_req_{idx}"),
                            description=item.get("description", "custom disclosure"),
                            patterns=item["patterns"],
                        )
                    )

    return config
