"""Smoke tests for the VoxGuard Streamlit dashboard."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_loads_and_runs_sample_dataset() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    at = AppTest.from_file(str(app_path)).run()
    assert not at.exception

    load_sample_btn = next(b for b in at.button if b.label == "Load Sample")
    load_sample_btn.click().run()
    assert not at.exception

    metric_values = [m.value for m in at.metric]
    assert metric_values == ["6", "5", "1", "7"]
