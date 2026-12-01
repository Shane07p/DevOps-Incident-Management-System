"""
recorded_tools.py - Offline evidence tools over the recorded demo-shop scenarios (#91, #92).
---------------------------------------------------------------------------------------------
The same tool names an investigation uses, answered from the recordings in data/fixtures/scenarios
instead of a live evidence bundle. Tests and evaluation use them to run the agent loop and the log,
deploy and metric algorithms against real recorded data. /investigate never does: it always
investigates the bundle the backend sends (agent_tools.build_bundle_tool_registry).
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from agent_tools import EvidenceItem, ToolDefinition, ToolRegistry, ToolResult
from log_patterns import (
    find_log_patterns,
    load_recorded_logs,
    parse_time,
)
from metric_baseline import (
    DEFAULT_RECORDED_METRICS,
    find_metric_anomalies,
)
from deploy_window import (
    DEFAULT_RECORDED_DEPLOYS,
    find_deploy_events,
)

DATA_DIR = Path(__file__).resolve().parent / "data" / "fixtures"
SCENARIOS_DIR = DATA_DIR / "scenarios"
DEFAULT_LOG_FIXTURE = SCENARIOS_DIR / "SCN-01" / "logs.jsonl"
if not DEFAULT_LOG_FIXTURE.exists():
    _legacy = DATA_DIR / "demo_shop_slow_gateway.jsonl"
    if _legacy.exists():
        DEFAULT_LOG_FIXTURE = _legacy


# ---------------------------------------------------------------------------
# Concrete Demo Shop Evidence Tools
# ---------------------------------------------------------------------------

def query_log_patterns(
    service: str,
    incident_start: str,
    incident_end: str,
    query_base_url: str = "",
    datasource_uid: str = "",
) -> ToolResult:
    """
    Search recorded Demo Shop logs for new or spiking patterns using Issue #92 implementation.
    The log fixture path is determined internally; callers cannot override it.
    """
    target_path = DEFAULT_LOG_FIXTURE
    if not target_path.exists():
        return ToolResult(
            tool_name="query_log_patterns",
            success=False,
            error=f"Recorded log fixture not found at {target_path}",
        )

    try:
        logs = load_recorded_logs(target_path)
        patterns = find_log_patterns(
            logs=logs,
            service=service,
            incident_start=incident_start,
            incident_end=incident_end,
            query_base_url=query_base_url,
            datasource_uid=datasource_uid,
        )
    except Exception as exc:
        return ToolResult(
            tool_name="query_log_patterns",
            success=False,
            error=f"Log pattern analysis failed: {exc}",
        )

    evidence_items: List[EvidenceItem] = []
    for idx, p in enumerate(patterns):
        ev_id = f"ev-log-{idx}"
        status_desc = "is new (0 before)" if p["status"] == "new" else f"is spiking ({p['count_before']} before)"
        content = (
            f"Log pattern '{p['pattern']}' on '{service}' {status_desc} "
            f"with {p['count_after']} occurrences during the incident window"
        )
        if p.get("query_url"):
            content += f" (Explore: {p['query_url']})"

        evidence_items.append(
            EvidenceItem(
                id=ev_id,
                source_tool="query_log_patterns",
                evidence_type="log_pattern",
                content=content,
                details=p,
            )
        )

    return ToolResult(
        tool_name="query_log_patterns",
        success=True,
        data={"service": service, "patterns_found": len(patterns), "patterns": patterns},
        evidence_items=evidence_items,
    )


# Recorded Demo Shop deploys fixture matching Issue #76 / SCN-03
DEMO_SHOP_RECORDED_DEPLOYS = DEFAULT_RECORDED_DEPLOYS


def query_deploy_events(
    service: str,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    incident_start: Optional[str] = None,
    incident_end: Optional[str] = None,
    lookback_minutes: int = 120,
    include_dependencies: Optional[bool] = None,
) -> ToolResult:
    """
    Query recorded deployments for the target service within an optional time range.
    Defaults to including upstream dependencies when incident_start is provided.
    """
    if include_dependencies is None:
        include_dependencies = bool(incident_start)

    try:
        matching_deploys = find_deploy_events(
            deploys=DEMO_SHOP_RECORDED_DEPLOYS,
            service=service,
            incident_start=incident_start,
            incident_end=incident_end,
            start_time=start_time,
            end_time=end_time,
            lookback_minutes=lookback_minutes,
            include_dependencies=include_dependencies,
        )
    except Exception as exc:
        return ToolResult(
            tool_name="query_deploy_events",
            success=False,
            error=f"Invalid timestamp format: {exc}",
        )

    evidence_items: List[EvidenceItem] = []
    for idx, dep in enumerate(matching_deploys):
        ev_id = f"ev-deploy-{idx}"
        content = (
            f"Deploy commit {dep['commit']} to '{dep['service']}' deployed version {dep['version']} "
            f"(prev: {dep['previous_version']}) at {dep['timestamp']} by {dep['author']}: {dep['message']}"
        )
        evidence_items.append(
            EvidenceItem(
                id=ev_id,
                source_tool="query_deploy_events",
                evidence_type="deploy_event",
                content=content,
                details=dep,
            )
        )

    return ToolResult(
        tool_name="query_deploy_events",
        success=True,
        data={"service": service, "deploys": matching_deploys},
        evidence_items=evidence_items,
    )


# Recorded Demo Shop metric baselines and anomalies matching the 5 fault scenarios (SCN-01 to SCN-05)
DEMO_SHOP_RECORDED_METRICS = DEFAULT_RECORDED_METRICS


def query_metric_anomalies(
    service: str,
    metric_name: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
) -> ToolResult:
    """
    Query recorded metric baselines vs anomalous values for the target service, observed within an
    optional time range, as query_deploy_events does.
    """
    try:
        metrics = find_metric_anomalies(
            service=service,
            metric_records=DEMO_SHOP_RECORDED_METRICS,
            metric_name=metric_name,
            start_time=start_time,
            end_time=end_time,
        )
    except Exception as exc:
        return ToolResult(
            tool_name="query_metric_anomalies",
            success=False,
            error=f"Invalid timestamp format: {exc}",
        )

    evidence_items: List[EvidenceItem] = []
    for idx, m in enumerate(metrics):
        ev_id = f"ev-metric-{idx}"
        content = f"Metric anomaly on '{service}': {m['metric']} - {m['observation']}"
        if m.get("query_url"):
            content += f" (Explore: {m['query_url']})"
        evidence_items.append(
            EvidenceItem(
                id=ev_id,
                source_tool="query_metric_anomalies",
                evidence_type="metric_anomaly",
                content=content,
                details=m,
            )
        )

    return ToolResult(
        tool_name="query_metric_anomalies",
        success=True,
        data={"service": service, "anomalies": metrics},
        evidence_items=evidence_items,
    )


DEMO_SHOP_SERVICES = {
    "payments": {
        "status": "degraded",
        "description": "Payment authorization service",
        "dependencies": ["bank_gateway"],
        "dependents": ["checkout"],
    },
    "checkout": {
        "status": "degraded",
        "description": "Checkout and cart completion service",
        "dependencies": ["payments", "search", "order-fulfillment"],
        "dependents": [],
    },
    "search": {
        "status": "healthy",
        "description": "Product catalog search service",
        "dependencies": [],
        "dependents": ["checkout"],
    },
    "order-fulfillment": {
        "status": "degraded",
        "description": "Background order processing queue worker",
        "dependencies": [],
        "dependents": ["checkout"],
    },
}


def get_service_health(service: str) -> ToolResult:
    """
    Get recorded health status and dependency topology for a service.
    """
    info = DEMO_SHOP_SERVICES.get(service.lower())
    if not info:
        return ToolResult(
            tool_name="get_service_health",
            success=False,
            error=f"Service '{service}' not found in Demo Shop catalog.",
        )

    ev_id = "ev-health-0"
    content = f"Service '{service}' status is '{info['status']}'. Dependencies: {info['dependencies']}."
    evidence_items = [
        EvidenceItem(
            id=ev_id,
            source_tool="get_service_health",
            evidence_type="service_health",
            content=content,
            details=info,
        )
    ]

    return ToolResult(
        tool_name="get_service_health",
        success=True,
        data={"service": service, "info": info},
        evidence_items=evidence_items,
    )


def build_recorded_tool_registry() -> ToolRegistry:
    """A ToolRegistry over the demo-shop recordings, for tests and evaluation; never for a live incident."""
    registry = ToolRegistry()

    registry.register(
        ToolDefinition(
            name="query_log_patterns",
            description="Searches recorded demo-shop logs for new or spiking event patterns between pre-incident baseline and incident windows.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "service": {"type": "string", "description": "Service name (e.g. payments, checkout)"},
                    "incident_start": {"type": "string", "description": "ISO-8601 UTC timestamp of incident start"},
                    "incident_end": {"type": "string", "description": "ISO-8601 UTC timestamp of incident end"},
                    "query_base_url": {"type": "string", "description": "Optional Grafana explore URL"},
                    "datasource_uid": {"type": "string", "description": "Optional Loki datasource UID"},
                },
                "required": ["service", "incident_start", "incident_end"],
            },
            func=query_log_patterns,
        )
    )

    registry.register(
        ToolDefinition(
            name="query_deploy_events",
            description="Queries recorded deployment history for a service to identify recent version or config changes.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "service": {"type": "string", "description": "Service name"},
                    "start_time": {"type": "string", "description": "Optional start timestamp"},
                    "end_time": {"type": "string", "description": "Optional end timestamp"},
                    "incident_start": {"type": "string", "description": "ISO-8601 UTC timestamp of incident start"},
                    "incident_end": {"type": "string", "description": "Optional ISO-8601 UTC timestamp of incident end"},
                    "lookback_minutes": {"type": "integer", "description": "Lookback window in minutes (default: 120)"},
                    "include_dependencies": {"type": "boolean", "description": "Whether to include deployments of upstream dependencies (default: True when incident_start is provided)"},
                },
                "required": ["service"],
            },
            func=query_deploy_events,
        )
    )

    registry.register(
        ToolDefinition(
            name="query_metric_anomalies",
            description="Queries recorded statistical metric anomalies (latency, error rate, queue depth, cert days) against baseline.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "service": {"type": "string", "description": "Service name"},
                    "metric_name": {"type": "string", "description": "Optional specific metric name"},
                    "start_time": {"type": "string", "description": "Optional start timestamp"},
                    "end_time": {"type": "string", "description": "Optional end timestamp"},
                },
                "required": ["service"],
            },
            func=query_metric_anomalies,
        )
    )

    registry.register(
        ToolDefinition(
            name="get_service_health",
            description="Gets the recorded operational health status, dependencies, and dependents for a service.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "service": {"type": "string", "description": "Service name"},
                },
                "required": ["service"],
            },
            func=get_service_health,
        )
    )

    return registry
