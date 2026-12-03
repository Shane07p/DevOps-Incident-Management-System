"""Failure and compatibility paths for the offline tools over existing recordings."""

import runpy
from pathlib import Path

import pytest

import recorded_tools


def test_missing_log_capture_returns_an_explicit_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(recorded_tools, "DEFAULT_LOG_FIXTURE", tmp_path / "absent.jsonl")
    result = recorded_tools.query_log_patterns("payments", "2026-10-27T08:16:07Z", "2026-10-27T08:16:27Z")
    assert not result.success
    assert "Recorded log fixture not found" in result.error


@pytest.mark.parametrize("has_legacy_fixture", [True, False])
def test_a_legacy_capture_can_still_be_loaded(monkeypatch, has_legacy_fixture):
    legacy_fixture = recorded_tools.DATA_DIR / "demo_shop_slow_gateway.jsonl"
    primary = recorded_tools.SCENARIOS_DIR / "SCN-01" / "logs.jsonl"
    exists = Path.exists
    missing = {primary} if has_legacy_fixture else {primary, legacy_fixture}
    monkeypatch.setattr(Path, "exists", lambda path: path not in missing and exists(path))

    offline = runpy.run_path(recorded_tools.__file__)
    assert offline["DEFAULT_LOG_FIXTURE"] == (legacy_fixture if has_legacy_fixture else primary)
    result = offline["query_log_patterns"]("payments", "2026-10-27T08:16:07Z", "2026-10-27T08:16:27Z")
    if has_legacy_fixture:
        assert result.success
        assert result.evidence_items
    else:
        assert not result.success
        assert "Recorded log fixture not found" in result.error


def test_invalid_recording_windows_return_tool_errors():
    logs = recorded_tools.query_log_patterns("payments", "invalid", "2026-10-27T08:16:27Z")
    metrics = recorded_tools.query_metric_anomalies("payments", start_time="invalid")
    assert not logs.success and "Log pattern analysis failed" in logs.error
    assert not metrics.success and "Invalid timestamp format" in metrics.error


def test_a_recorded_log_pattern_can_link_to_grafana_explore():
    result = recorded_tools.query_log_patterns(
        "payments", "2026-10-27T08:16:07Z", "2026-10-27T08:16:27Z",
        query_base_url="https://grafana.example.test", datasource_uid="stub-loki",
    )
    assert result.success
    assert result.evidence_items
    assert all("Explore: https://grafana.example.test/explore?" in item.content for item in result.evidence_items)


def test_unknown_service_never_returns_default_evidence():
    result = recorded_tools.get_service_health("unrecorded-service")
    assert not result.success
    assert "not found" in result.error
    assert not result.evidence_items
