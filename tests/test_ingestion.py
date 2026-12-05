"""Tests for conversation ingestion and malformed record handling."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from voxguard.ingestion import load_file, load_records


def test_load_valid_records_groups_and_sorts() -> None:
    records = [
        {
            "call_id": "C1",
            "speaker": "Agent",
            "timestamp": "2026-12-01T10:00:10Z",
            "text": "Second turn",
        },
        {
            "call_id": "C1",
            "speaker": "customer",
            "timestamp": "2026-12-01T10:00:00Z",
            "text": "First turn",
            "action": "greet",
        },
    ]
    res = load_records(records)
    assert res.total_records == 2
    assert res.valid_records == 2
    assert res.malformed_records == []
    assert [t.text for t in res.conversations["C1"]] == ["First turn", "Second turn"]
    assert res.conversations["C1"][0].action == "greet"
    assert res.conversations["C1"][1].speaker == "agent"


def test_malformed_records_are_isolated() -> None:
    records = [
        "not-a-dict",
        {"call_id": "C1", "speaker": "agent", "timestamp": "2026-12-01T10:00:00Z"},  # missing text
        {"call_id": "C1", "speaker": "agent", "timestamp": "not-a-date", "text": "hi"},
        {"call_id": "C1", "speaker": "agent", "timestamp": "2026-12-01T10:00:00Z", "text": "   "},
        {"call_id": "C1", "speaker": "agent", "timestamp": "2026-12-01T10:00:00Z", "text": "ok", "action": 123},
        {"call_id": "C2", "speaker": "agent", "timestamp": "2026-12-01T10:00:00Z", "text": "Valid"},
    ]
    res = load_records(records)
    assert res.total_records == 6
    assert res.valid_records == 1
    assert len(res.malformed_records) == 5
    assert "C2" in res.conversations


def test_load_jsonl_handles_bad_lines(tmp_path: Path) -> None:
    jsonl_file = tmp_path / "calls.jsonl"
    jsonl_file.write_text(
        "\n".join(
            [
                json.dumps({"call_id": "C1", "speaker": "agent", "timestamp": "2026-12-01T10:00:00Z", "text": "Hello"}),
                "{broken json",
                json.dumps({"call_id": "C1", "speaker": "customer", "timestamp": "2026-12-01T10:00:05Z", "text": "Hi"}),
            ]
        ),
        encoding="utf-8",
    )
    res = load_file(jsonl_file)
    assert res.total_records == 3
    assert res.valid_records == 2
    assert len(res.malformed_records) == 1
    assert "Invalid JSON" in res.malformed_records[0].reason


def test_load_missing_file_raises() -> None:
    with pytest.raises(FileNotFoundError):
        load_file("nonexistent_file.json")
