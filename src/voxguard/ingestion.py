"""Conversation record loading and validation for VoxGuard V1."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from voxguard.models import ConversationTurn, IngestionResult, MalformedRecord

REQUIRED_FIELDS = ("call_id", "speaker", "timestamp", "text")


def _is_valid_timestamp(value: str) -> bool:
    """Validate ISO-8601 timestamp string (supports trailing Z)."""
    normalized = value.strip()
    if not normalized:
        return False
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        datetime.fromisoformat(normalized)
        return True
    except ValueError:
        return False


def validate_record(raw: Any, source_index: int) -> tuple[ConversationTurn | None, MalformedRecord | None]:
    """Validate a single raw record dict into a ConversationTurn or MalformedRecord."""
    if not isinstance(raw, dict):
        return None, MalformedRecord(
            source_index=source_index,
            reason=f"Record must be a JSON object, got {type(raw).__name__}",
            raw_data=raw,
        )

    missing = [f for f in REQUIRED_FIELDS if f not in raw or raw[f] is None]
    if missing:
        return None, MalformedRecord(
            source_index=source_index,
            reason=f"Missing required field(s): {', '.join(missing)}",
            raw_data=raw,
        )

    for field_name in REQUIRED_FIELDS:
        val = raw[field_name]
        if not isinstance(val, str) or not val.strip():
            return None, MalformedRecord(
                source_index=source_index,
                reason=f"Field '{field_name}' must be a non-empty string",
                raw_data=raw,
            )

    timestamp = raw["timestamp"].strip()
    if not _is_valid_timestamp(timestamp):
        return None, MalformedRecord(
            source_index=source_index,
            reason=f"Invalid ISO-8601 timestamp: {timestamp!r}",
            raw_data=raw,
        )

    action = raw.get("action")
    if action is not None and not isinstance(action, str):
        return None, MalformedRecord(
            source_index=source_index,
            reason=f"Optional field 'action' must be a string or null, got {type(action).__name__}",
            raw_data=raw,
        )

    clean_action = action.strip() if isinstance(action, str) and action.strip() else None

    turn = ConversationTurn(
        call_id=raw["call_id"].strip(),
        speaker=raw["speaker"].strip().lower(),
        timestamp=timestamp,
        text=raw["text"].strip(),
        action=clean_action,
        turn_index=source_index,
    )
    return turn, None


def load_records(records: list[Any]) -> IngestionResult:
    """Validate an in-memory list of raw records and group by call_id."""
    result = IngestionResult(total_records=len(records))

    for idx, raw in enumerate(records):
        turn, err = validate_record(raw, source_index=idx)
        if err is not None:
            result.malformed_records.append(err)
            continue
        assert turn is not None
        result.valid_records += 1
        result.conversations.setdefault(turn.call_id, []).append(turn)

    for call_id in sorted(result.conversations):
        result.conversations[call_id].sort(key=lambda t: (t.timestamp, t.turn_index))

    return result


def load_file(path: str | Path) -> IngestionResult:
    """Load conversation records from a JSON or JSONL file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    suffix = file_path.suffix.lower()
    raw_text = file_path.read_text(encoding="utf-8")

    if suffix == ".jsonl":
        return _load_jsonl_text(raw_text)
    return _load_json_text(raw_text)


def _load_jsonl_text(raw_text: str) -> IngestionResult:
    result = IngestionResult()
    for line_num, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        result.total_records += 1
        try:
            raw = json.loads(stripped)
        except json.JSONDecodeError as exc:
            result.malformed_records.append(
                MalformedRecord(
                    source_index=line_num,
                    reason=f"Invalid JSON on line {line_num}: {exc.msg}",
                    raw_data=stripped,
                )
            )
            continue

        turn, err = validate_record(raw, source_index=line_num)
        if err is not None:
            result.malformed_records.append(err)
            continue
        assert turn is not None
        result.valid_records += 1
        result.conversations.setdefault(turn.call_id, []).append(turn)

    for call_id in sorted(result.conversations):
        result.conversations[call_id].sort(key=lambda t: (t.timestamp, t.turn_index))
    return result


def _load_json_text(raw_text: str) -> IngestionResult:
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON input: {exc.msg}") from exc

    if isinstance(payload, dict):
        for key in ("records", "turns", "conversations"):
            if key in payload and isinstance(payload[key], list):
                payload = payload[key]
                break

    if not isinstance(payload, list):
        raise ValueError("JSON input must be a list of records or an object containing 'records'/'turns'.")

    return load_records(payload)
