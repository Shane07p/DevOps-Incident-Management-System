"""
test_deploy_window.py - Unit and Integration Tests for Deploy-Window Evidence (Issue #93).
------------------------------------------------------------------------------------------
Tests deploy lookback windows, dependency service correlation, rollback detection,
relevance classification, and boundary conditions.
"""

from datetime import datetime, timezone
import pytest

from deploy_window import (
    DEFAULT_RECORDED_DEPLOYS,
    build_deploy_url,
    find_deploy_events,
    is_rollback,
    parse_time,
)


def test_is_rollback_detection():
    assert is_rollback("v1.0.0", "v1.0.1", "Routine release") is True  # Downgrade
    assert is_rollback("v1.0.1", "v1.0.0", "Rollback to stable v1.0.0") is True
    assert is_rollback("v1.0.1", "v1.0.0", "Revert broken commit a1b2c3d") is True
    assert is_rollback("v1.0.0-rollback", "v1.0.1", "Hotfix") is True
    assert is_rollback("v1.0.1", "v1.0.0", "Normal feature release") is False


def test_build_deploy_url():
    url = build_deploy_url("https://deploy.example.com", "checkout", "a1b2c3d")
    assert url == "https://deploy.example.com/deploys/checkout/a1b2c3d"
    assert build_deploy_url("", "checkout", "a1b2c3d") == ""
    assert build_deploy_url("https://deploy.example.com", "checkout", "") == ""


def test_find_deploy_events_direct_match():
    deploys = find_deploy_events(
        service="checkout",
        start_time="2026-11-08T15:00:00Z",
        end_time="2026-11-08T15:30:00Z",
    )
    assert len(deploys) == 1
    dep = deploys[0]
    assert dep["service"] == "checkout"
    assert dep["version"] == "v1.0.1-broken"
    assert dep["is_direct"] is True
    assert dep["relevance"] == "direct"


def test_find_deploy_events_lookback_window():
    # Incident started at 15:25:00Z, deploy was at 15:22:51Z (approx 2.1 minutes prior)
    deploys = find_deploy_events(
        service="checkout",
        incident_start="2026-11-08T15:25:00Z",
        lookback_minutes=60,
    )
    assert len(deploys) == 1
    dep = deploys[0]
    assert dep["version"] == "v1.0.1-broken"
    assert dep["minutes_before_incident"] == pytest.approx(2.1, abs=0.2)


def test_find_deploy_events_lookback_window_boundary():
    # Deploy at 15:22:51Z.
    # Lookback window starting after deploy (at 15:35:00 with lookback=10m => window is 15:25 to 15:35)
    deploys_outside = find_deploy_events(
        service="checkout",
        incident_start="2026-11-08T15:35:00Z",
        lookback_minutes=10,
    )
    assert len(deploys_outside) == 0

    # Lookback window containing deploy (at 15:35:00 with lookback=20m => window is 15:15 to 15:35)
    deploys_inside = find_deploy_events(
        service="checkout",
        incident_start="2026-11-08T15:35:00Z",
        lookback_minutes=20,
    )
    assert len(deploys_inside) == 1


def test_find_deploy_events_dependency_service_correlation():
    custom_deploys = [
        {
            "service": "checkout",
            "version": "v1.0.2",
            "previous_version": "v1.0.1",
            "timestamp": "2026-10-27T08:10:00Z",
            "commit": "c001",
            "author": "ci-bot",
            "status": "completed",
            "message": "Direct checkout release",
        },
        {
            "service": "payments",
            "version": "v2.0.0",
            "previous_version": "v1.9.9",
            "timestamp": "2026-10-27T08:05:00Z",
            "commit": "p001",
            "author": "ci-bot",
            "status": "completed",
            "message": "Payments API upgrade",
        },
        {
            "service": "unrelated",
            "version": "v3.0.0",
            "previous_version": "v2.9.9",
            "timestamp": "2026-10-27T08:00:00Z",
            "commit": "u001",
            "author": "ci-bot",
            "status": "completed",
            "message": "Unrelated service deploy",
        },
    ]

    # Without dependencies: only checkout
    direct_only = find_deploy_events(
        deploys=custom_deploys,
        service="checkout",
        incident_start="2026-10-27T08:15:00Z",
        lookback_minutes=60,
        include_dependencies=False,
    )
    assert len(direct_only) == 1
    assert direct_only[0]["service"] == "checkout"
    assert direct_only[0]["relevance"] == "direct"

    # With dependencies: checkout depends on payments, so payments is included, but unrelated is excluded
    with_deps = find_deploy_events(
        deploys=custom_deploys,
        service="checkout",
        incident_start="2026-10-27T08:15:00Z",
        lookback_minutes=60,
        include_dependencies=True,
    )
    services_found = [d["service"] for d in with_deps]
    assert services_found == ["checkout", "payments"]

    checkout_dep = next(d for d in with_deps if d["service"] == "checkout")
    payments_dep = next(d for d in with_deps if d["service"] == "payments")

    assert checkout_dep["relevance"] == "direct"
    assert checkout_dep["is_direct"] is True
    assert payments_dep["relevance"] == "dependency"
    assert payments_dep["is_direct"] is False


def test_find_deploy_events_timezone_offsets():
    # 15:22:51Z in +05:30 is 20:52:51+05:30
    deploys = find_deploy_events(
        service="checkout",
        start_time="2026-11-08T20:50:00+05:30",
        end_time="2026-11-08T20:55:00+05:30",
    )
    assert len(deploys) == 1
    assert deploys[0]["version"] == "v1.0.1-broken"


def test_find_deploy_events_rejects_reversed_time():
    with pytest.raises(ValueError, match="end_time must be after or equal to start_time"):
        find_deploy_events(
            service="checkout",
            start_time="2026-11-08T16:00:00Z",
            end_time="2026-11-08T15:00:00Z",
        )


def test_find_deploy_events_unknown_service():
    deploys = find_deploy_events(
        service="non-existent-service",
        start_time="2026-11-08T15:00:00Z",
        end_time="2026-11-08T16:00:00Z",
    )
    assert deploys == []


# The recordings hold no deploy for checkout's dependencies, so these tests add one
# payments deploy (payments is a checkout dependency) to tell the two cases apart.
PAYMENTS_DEPENDENCY_DEPLOY = {
    "service": "payments",
    "version": "v2.3.0",
    "previous_version": "v2.2.9",
    "timestamp": "2026-11-08T15:20:00Z",
    "commit": "d4e5f6a",
    "author": "ci-bot",
    "status": "completed",
    "message": "Deployed v2.3.0 to payments service",
}


@pytest.fixture
def deploys_with_dependency(monkeypatch):
    import recorded_tools

    monkeypatch.setattr(
        recorded_tools,
        "DEMO_SHOP_RECORDED_DEPLOYS",
        [*DEFAULT_RECORDED_DEPLOYS, PAYMENTS_DEPENDENCY_DEPLOY],
    )
    return recorded_tools.build_recorded_tool_registry()


def test_query_deploy_events_via_registry_execute(deploys_with_dependency):
    # Agent calls query_deploy_events with incident_start and include_dependencies=True
    result = deploys_with_dependency.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "incident_start": "2026-11-08T15:25:00Z",
            "include_dependencies": True,
        },
    )
    assert result.success is True
    relevance = {d["service"]: d["relevance"] for d in result.data["deploys"]}
    assert relevance == {"checkout": "direct", "payments": "dependency"}


def test_query_deploy_events_via_registry_execute_defaults_dependencies(deploys_with_dependency):
    # When incident_start is given, include_dependencies defaults to True
    result = deploys_with_dependency.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "incident_start": "2026-11-08T15:25:00Z",
        },
    )
    assert result.success is True
    payments = next(d for d in result.data["deploys"] if d["service"] == "payments")
    assert payments["relevance"] == "dependency"
    assert payments["version"] == "v2.3.0"


def test_query_deploy_events_via_registry_execute_without_dependencies(deploys_with_dependency):
    result = deploys_with_dependency.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "incident_start": "2026-11-08T15:25:00Z",
            "include_dependencies": False,
        },
    )
    assert result.success is True
    assert [d["service"] for d in result.data["deploys"]] == ["checkout"]


# ---------------------------------------------------------------------------
# Loading recordings, unreadable versions and deploys, incident end, deploy links
# ---------------------------------------------------------------------------

import json
import sys
from pathlib import Path

from deploy_window import load_recorded_deploys

RECORDED_SCN_03 = Path(__file__).resolve().parents[1] / "data" / "fixtures" / "scenarios" / "SCN-03"


def recorded_scn03_deploy():
    return json.loads((RECORDED_SCN_03 / "deploy_events.json").read_text(encoding="utf-8"))[0]


def test_loading_from_a_missing_directory_finds_no_deploys(tmp_path):
    assert load_recorded_deploys(tmp_path / "missing") == []


def test_loading_skips_scenarios_without_a_readable_deploy_list(tmp_path):
    for name in ("SCN-01", "SCN-02", "SCN-03", "SCN-04"):
        (tmp_path / name).mkdir()
    (tmp_path / "SCN-02" / "deploy_events.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "SCN-03" / "deploy_events.json").write_text(
        (RECORDED_SCN_03 / "deploy_events.json").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "SCN-04" / "deploy_events.json").write_text(json.dumps({"service": "checkout"}), encoding="utf-8")

    assert load_recorded_deploys(tmp_path) == [recorded_scn03_deploy()]


def test_a_version_without_a_number_is_not_a_rollback():
    assert is_rollback("latest", "v1.0.0", "Routine release") is False


def test_a_version_too_long_to_compare_is_not_called_a_rollback(monkeypatch):
    # Python refuses to read integers longer than its digit limit; the comparison gives up instead of failing.
    limit = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(640)
    try:
        assert is_rollback("v1.0.0", "v" + "9" * 1000 + ".0.0", "Routine release") is False
    finally:
        sys.set_int_max_str_digits(limit)


def test_incident_end_bounds_the_window_and_links_point_at_the_deploy():
    deploy = recorded_scn03_deploy()

    found = find_deploy_events(
        deploys=[deploy, {"service": "checkout", "version": "v9"}, {"service": "checkout", "timestamp": "yesterday"}],
        service="checkout",
        incident_start="2026-11-08T15:23:51Z",
        incident_end="2026-11-08T15:30:00Z",
        deploy_base_url="https://deploy.example.com/",
    )

    assert [d["version"] for d in found] == ["v1.0.1-broken"]
    assert found[0]["minutes_before_incident"] == 1.0
    assert found[0]["deploy_url"] == "https://deploy.example.com/deploys/checkout/a1b2c3d"


def test_a_deploy_after_the_incident_end_is_left_out():
    found = find_deploy_events(
        deploys=[recorded_scn03_deploy()],
        service="checkout",
        incident_start="2026-11-08T15:20:00Z",
        incident_end="2026-11-08T15:21:00Z",
    )

    assert found == []
