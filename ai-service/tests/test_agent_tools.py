"""The ToolRegistry's argument checks and the evidence-bundle tools' filtering (#91, #242)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_tools import EvidenceBundle, ToolDefinition, ToolRegistry, ToolResult, build_bundle_tool_registry

SCN_03 = Path(__file__).resolve().parents[1] / "data" / "fixtures" / "scenarios" / "SCN-03"


def registry_with(func, properties) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(ToolDefinition(name="probe", description="A probe tool.",
                                     parameters_schema={"type": "object", "properties": properties}, func=func))
    return registry


def ok(**kwargs) -> ToolResult:
    return ToolResult(tool_name="probe", success=True, data=kwargs)


@pytest.mark.parametrize(
    "properties, args, error",
    [
        ({"dry_run": {"type": "boolean"}}, {"dry_run": "yes"}, "Invalid argument 'dry_run': expected boolean, got str"),
        ({"ratio": {"type": "number"}}, {"ratio": "1.5"}, "Invalid argument 'ratio': expected number, got str"),
        ({"count": {"type": "integer"}}, {"count": 2.5}, "Invalid argument 'count': expected integer, got float"),
        ({"count": {"type": "integer"}}, {"count": True}, "Invalid argument 'count': expected integer, got bool"),
    ],
)
def test_arguments_of_the_wrong_type_are_refused_before_the_tool_runs(properties, args, error):
    calls = []
    result = registry_with(lambda **kwargs: calls.append(kwargs) or ok(**kwargs), properties).execute("probe", args)

    assert result.success is False
    assert result.error == error
    assert calls == []


def test_arguments_of_the_right_type_reach_the_tool():
    properties = {"dry_run": {"type": "boolean"}, "ratio": {"type": "number"}, "count": {"type": "integer"},
                  "note": {"description": "untyped"}}

    result = registry_with(ok, properties).execute("probe", {"dry_run": False, "ratio": 2, "count": 3, "note": None})

    assert result.success is True
    assert result.data == {"dry_run": False, "ratio": 2, "count": 3, "note": None}


def test_a_declared_argument_the_tool_does_not_take_is_an_argument_mismatch():
    def takes_nothing() -> ToolResult:
        return ok()

    result = registry_with(takes_nothing, {"service": {"type": "string"}}).execute("probe", {"service": "payments"})

    assert result.success is False
    assert result.error.startswith("Argument mismatch for tool 'probe':")
    assert "service" in result.error


def test_a_failing_tool_becomes_a_failed_result():
    def broken() -> ToolResult:
        raise RuntimeError("backend unreachable")

    result = registry_with(broken, {}).execute("probe", {})

    assert result.success is False
    assert result.error == "Tool 'probe' failed with unhandled exception: backend unreachable"


def test_log_lines_without_a_message_are_not_patterns():
    bundle = EvidenceBundle(logs=[
        {"level": "info", "message": "payment.authorized"},
        {"level": "ERROR", "message": "   "},
        {"level": "ERROR"},
        {"level": "error", "message": "payment.gateway.slow"},
    ])

    result = build_bundle_tool_registry(bundle).execute("query_log_patterns", {"service": "payments"})

    assert [p["pattern"] for p in result.data["patterns"]] == ["payment.gateway.slow", "payment.authorized"]
    assert result.data["patterns"][0]["level"] == "ERROR"


def test_deploys_of_other_services_are_left_out_and_spacing_in_names_is_ignored():
    recorded_deploy = json.loads((SCN_03 / "deploy_events.json").read_text(encoding="utf-8"))[0]
    bundle = EvidenceBundle(deploys=[
        recorded_deploy,
        {"service": "Order Fulfillment", "version": "v2.4.0", "commit": "f00d123"},
        {"service": "", "version": "v0.0.1"},
    ])
    registry = build_bundle_tool_registry(bundle)

    checkout = registry.execute("query_deploy_events", {"service": "checkout"})
    fulfillment = registry.execute("query_deploy_events", {"service": "order-fulfillment"})

    assert [d["version"] for d in checkout.data["deploys"]] == ["v1.0.1-broken", "v0.0.1"]
    assert [d["version"] for d in fulfillment.data["deploys"]] == ["v2.4.0", "v0.0.1"]
    assert "v1.0.1-broken" in checkout.evidence_items[0].content


def test_metric_queries_filter_by_name_and_report_empty_series():
    bundle = EvidenceBundle(metrics=[
        {"metric": "demo_queue_depth", "points": [{"value": 1}, {"value": 8}]},
        {"metric": "demo_queue_lag_seconds", "points": [{"value": None}, "not a point"]},
    ])
    registry = build_bundle_tool_registry(bundle)

    lag = registry.execute("query_metric_anomalies", {"service": "order-fulfillment",
                                                      "metric_name": "demo_queue_lag_seconds"})

    (anomaly,) = lag.data["anomalies"]
    assert anomaly["metric"] == "demo_queue_lag_seconds"
    assert anomaly["point_count"] == 0
    assert anomaly["observation"] == "Metric 'demo_queue_lag_seconds' on 'order-fulfillment': no data points in window."
    assert lag.evidence_items[0].id == "ev-metric-1"
