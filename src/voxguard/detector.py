"""Deterministic violation detector for VoxGuard V1."""

from __future__ import annotations

from voxguard.models import ConversationTurn, ViolationFinding
from voxguard.policies import CallPolicy, PolicyConfig, TurnPolicy, default_policy_config


class ViolationDetector:
    """Evaluates conversations against configured turn-level and call-level policies."""

    def __init__(self, config: PolicyConfig | None = None) -> None:
        self.config = config or default_policy_config()

    def evaluate_call(self, call_id: str, turns: list[ConversationTurn]) -> list[ViolationFinding]:
        """Evaluate a single call's turns and return deterministic findings."""
        findings: list[ViolationFinding] = []

        for turn in turns:
            for policy in self.config.turn_policies:
                if not policy.enabled:
                    continue
                if turn.speaker not in policy.target_speakers:
                    continue
                finding = self._evaluate_turn_policy(turn, policy)
                if finding is not None:
                    findings.append(finding)

        for call_policy in self.config.call_policies:
            if not call_policy.enabled:
                continue
            finding = self._evaluate_call_policy(call_id, turns, call_policy)
            if finding is not None:
                findings.append(finding)

        return sorted(
            findings,
            key=lambda f: (f.call_id, f.timestamp, f.policy_id, f.evidence),
        )

    def evaluate_all(self, conversations: dict[str, list[ConversationTurn]]) -> list[ViolationFinding]:
        """Evaluate all ingested conversations and return deterministically sorted findings."""
        all_findings: list[ViolationFinding] = []
        for call_id in sorted(conversations):
            all_findings.extend(self.evaluate_call(call_id, conversations[call_id]))
        return sorted(
            all_findings,
            key=lambda f: (f.call_id, f.timestamp, f.policy_id, f.evidence),
        )

    @staticmethod
    def _evaluate_turn_policy(turn: ConversationTurn, policy: TurnPolicy) -> ViolationFinding | None:
        matched_snippets: list[str] = []
        matched_descriptions: list[str] = []

        for rule in policy.rules:
            match = rule.search(turn.text)
            if match is not None:
                matched_snippets.append(match.group(0))
                matched_descriptions.append(rule.description)

        if not matched_snippets:
            return None

        evidence = f"Matched {matched_snippets!r} in turn: {turn.text!r}"
        if turn.action:
            evidence += f" [action={turn.action}]"

        explanation = policy.explanation_template.format(
            description=", ".join(matched_descriptions)
        )
        return ViolationFinding(
            call_id=turn.call_id,
            policy_id=policy.policy_id,
            policy_name=policy.name,
            severity=policy.severity,
            speaker=turn.speaker,
            timestamp=turn.timestamp,
            evidence=evidence,
            explanation=explanation,
        )

    @staticmethod
    def _evaluate_call_policy(
        call_id: str,
        turns: list[ConversationTurn],
        policy: CallPolicy,
    ) -> ViolationFinding | None:
        target_turns = [t for t in turns if t.speaker in policy.target_speakers]
        if not target_turns:
            return None

        texts = [t.text for t in target_turns]
        missing = [req.description for req in policy.requirements if not req.is_satisfied(texts)]
        if not missing:
            return None

        first_turn = target_turns[0]
        return ViolationFinding(
            call_id=call_id,
            policy_id=policy.policy_id,
            policy_name=policy.name,
            severity=policy.severity,
            speaker=first_turn.speaker,
            timestamp=first_turn.timestamp,
            evidence=f"Evaluated {len(target_turns)} agent turn(s); missing: {', '.join(missing)}",
            explanation=f"Call lacked mandatory disclosure(s): {', '.join(missing)}.",
        )
