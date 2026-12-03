"""
test_agent_loop.py - Automated Pytest Suite for Sprint 3 Issue #91.
-----------------------------------------------------------------------------
Validates:
  - Successful multi-step tool-calling investigation.
  - Correct dispatch and execution of registered evidence tools.
  - Tool argument validation (type errors, missing required parameters).
  - Rejection of unknown tool calls.
  - Evidence collection and ranking of supported hypotheses.
  - Strict evidence attribution: Every hypothesis cites verified EvidenceItem IDs.
  - Rejection/dropping of unsupported hypotheses (missing, empty, or fabricated citations).
  - Maximum tool-call step limit enforcement.
  - Wall-clock execution deadline enforcement.
  - Cumulative token budget enforcement.
  - Provider failure and malformed JSON recovery.
  - Tool execution failure handling without crashing loop.
  - Empty evidence scenarios yielding zero hypotheses.
  - POST /investigate endpoint integration tests via FastAPI TestClient.
  - Configuration environment variable reading and boundary validation.
"""

from __future__ import annotations

import asyncio
import json
import pytest
from fastapi.testclient import TestClient

from agent_loop import (
    AgentInvestigationLoop,
    AgentLimits,
    EvidenceVault,
    InvestigationRequest,
    InvestigationResult,
    RankedHypothesis,
)
from agent_tools import EvidenceBundle, EvidenceItem, ToolRegistry
from main import app, get_agent_timeout, get_investigation_provider
from recorded_tools import (
    build_recorded_tool_registry,
    get_service_health,
    query_deploy_events,
    query_log_patterns,
    query_metric_anomalies,
)
from providers import MockProvider, ModelTurnResponse, ToolCallRequest


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def anyio_backend():
    return "asyncio"


# ---------------------------------------------------------------------------
# 1. Tool Registry & Evidence Tools Tests
# ---------------------------------------------------------------------------

def test_tool_registry_dispatches_query_log_patterns():
    registry = build_recorded_tool_registry()
    res = registry.execute(
        "query_log_patterns",
        {
            "service": "payments",
            "incident_start": "2026-10-27T08:16:07Z",
            "incident_end": "2026-10-27T08:16:27Z",
        },
    )
    assert res.success is True
    assert res.tool_name == "query_log_patterns"
    assert len(res.evidence_items) >= 1
    slow_pattern = next((ev for ev in res.evidence_items if "payment.gateway.slow" in ev.content), None)
    assert slow_pattern is not None
    assert slow_pattern.id == "ev-log-0"
    assert slow_pattern.evidence_type == "log_pattern"


def test_tool_registry_dispatches_query_deploy_events():
    registry = build_recorded_tool_registry()
    res = registry.execute("query_deploy_events", {"service": "checkout"})
    assert res.success is True
    assert len(res.evidence_items) >= 1
    assert any("v1.0.1-broken" in ev.content for ev in res.evidence_items)


def test_query_deploy_events_time_bounds_filter():
    registry = build_recorded_tool_registry()

    # 1. Matching range includes the recorded SCN-03 checkout deploy (2026-11-08T15:22:51.243380Z)
    res_match = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T15:00:00Z",
            "end_time": "2026-11-08T15:30:00Z",
        },
    )
    assert res_match.success is True
    assert len(res_match.data["deploys"]) == 1
    assert len(res_match.evidence_items) == 1
    assert res_match.data["deploys"][0]["version"] == "v1.0.1-broken"

    # 2. Before start_time excluded
    res_before = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T15:30:00Z",
        },
    )
    assert res_before.success is True
    assert len(res_before.data["deploys"]) == 0
    assert len(res_before.evidence_items) == 0

    # 3. After end_time excluded
    res_after = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "end_time": "2026-11-08T15:00:00Z",
        },
    )
    assert res_after.success is True
    assert len(res_after.data["deploys"]) == 0
    assert len(res_after.evidence_items) == 0

    # 4. Inclusive start and end boundaries (exact match at the recorded deploy time)
    res_inclusive = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T15:22:51.243380Z",
            "end_time": "2026-11-08T15:22:51.243380Z",
        },
    )
    assert res_inclusive.success is True
    assert len(res_inclusive.data["deploys"]) == 1
    assert len(res_inclusive.evidence_items) == 1

    # 5. Timezone offsets correctly converted to UTC
    # 15:22:51Z is 20:52:51+05:30
    res_offset_match = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T20:50:00+05:30",
            "end_time": "2026-11-08T21:00:00+05:30",
        },
    )
    assert res_offset_match.success is True
    assert len(res_offset_match.data["deploys"]) == 1
    assert len(res_offset_match.evidence_items) == 1

    res_offset_exclude = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T15:22:00+05:30",  # 09:52:00 UTC
            "end_time": "2026-11-08T15:30:00+05:30",    # 10:00:00 UTC, before the deploy at 15:22 UTC
        },
    )
    assert res_offset_exclude.success is True
    assert len(res_offset_exclude.data["deploys"]) == 0
    assert len(res_offset_exclude.evidence_items) == 0

    # 6. Naive timestamps treated as UTC per parse_time()
    res_naive_match = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T15:22:00",
            "end_time": "2026-11-08T15:25:00",
        },
    )
    assert res_naive_match.success is True
    assert len(res_naive_match.data["deploys"]) == 1
    assert len(res_naive_match.evidence_items) == 1

    res_naive_exclude = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "2026-11-08T15:30:00",
        },
    )
    assert res_naive_exclude.success is True
    assert len(res_naive_exclude.data["deploys"]) == 0
    assert len(res_naive_exclude.evidence_items) == 0

    # 7. Invalid timestamp format handled safely
    res_invalid = registry.execute(
        "query_deploy_events",
        {
            "service": "checkout",
            "start_time": "invalid-timestamp",
        },
    )
    assert res_invalid.success is False
    assert "Invalid timestamp" in res_invalid.error


def test_tool_registry_dispatches_query_metric_anomalies():
    registry = build_recorded_tool_registry()
    res = registry.execute("query_metric_anomalies", {"service": "payments"})
    assert res.success is True
    assert len(res.evidence_items) >= 1
    assert any("demo_http_request_duration_seconds" in ev.content for ev in res.evidence_items)


def test_tool_registry_dispatches_get_service_health():
    registry = build_recorded_tool_registry()
    res = registry.execute("get_service_health", {"service": "checkout"})
    assert res.success is True
    assert len(res.evidence_items) == 1
    assert "degraded" in res.evidence_items[0].content


def test_tool_registry_rejects_unknown_tool():
    registry = build_recorded_tool_registry()
    res = registry.execute("drop_database_now", {"service": "payments"})
    assert res.success is False
    assert "not registered" in res.error
    assert len(res.evidence_items) == 0


def test_tool_registry_validates_missing_required_arguments():
    registry = build_recorded_tool_registry()
    # query_log_patterns requires service, incident_start, incident_end
    res = registry.execute("query_log_patterns", {"service": "payments"})
    assert res.success is False
    assert "missing required fields" in res.error


def test_tool_registry_validates_argument_types():
    registry = build_recorded_tool_registry()
    # service must be string, pass integer instead
    res = registry.execute(
        "query_log_patterns",
        {"service": 12345, "incident_start": "2026-10-27T08:16:07Z", "incident_end": "2026-10-27T08:16:27Z"},
    )
    assert res.success is False
    assert "expected string" in res.error


# ---------------------------------------------------------------------------
# 2. Evidence Vault & Hypothesis Attribution Verification
# ---------------------------------------------------------------------------

def test_evidence_vault_add_many_collision_and_uniqueness():
    vault = EvidenceVault()
    # First batch with duplicate IDs
    ev1 = EvidenceItem(id="ev-dup", source_tool="t", evidence_type="e", content="c1")
    ev2 = EvidenceItem(id="ev-dup", source_tool="t", evidence_type="e", content="c2")
    stored1 = vault.add_many([ev1, ev2])
    assert len(vault.all_items()) == 2
    assert stored1[0].id == "ev-dup"
    assert stored1[1].id != "ev-dup"
    # Second batch adding another item with the original duplicate ID
    ev3 = EvidenceItem(id="ev-dup", source_tool="t", evidence_type="e", content="c3")
    stored2 = vault.add_many([ev3])
    assert len(vault.all_items()) == 3
    # Ensure the new ID is unique and not any of the previous ones
    new_ids = {item.id for item in stored2}
    assert len(new_ids) == 1
    new_id = next(iter(new_ids))
    assert new_id not in {"ev-dup", stored1[1].id}
    # Verify all IDs are retrievable
    for ev in vault.all_items():
        assert vault.get(ev.id) is ev

    vault = EvidenceVault()
    real_ev = EvidenceItem(
        id="ev-log-0",
        source_tool="query_log_patterns",
        evidence_type="log_pattern",
        content="some content",
        details={}
    )
    vault.add(real_ev)
    assert vault.get("ev-log-0") == real_ev


# ---------------------------------------------------------------------------
# Security regression tests for ToolRegistry argument validation
# ---------------------------------------------------------------------------



def test_tool_registry_rejects_unknown_argument():
    registry = build_recorded_tool_registry()
    result = registry.execute(
        "query_log_patterns",
        {
            "service": "payments",
            "incident_start": "2026-10-27T00:00:00Z",
            "incident_end": "2026-10-28T00:00:00Z",
            "unexpected": "value",
        },
    )
    assert not result.success
    assert "unexpected" in result.error


def test_tool_registry_rejects_log_file_path_argument():
    registry = build_recorded_tool_registry()
    result = registry.execute(
        "query_log_patterns",
        {
            "service": "payments",
            "incident_start": "2026-10-27T00:00:00Z",
            "incident_end": "2026-10-28T00:00:00Z",
            "log_file_path": "C:/tmp/malicious.jsonl",
        },
    )
    assert not result.success
    assert "log_file_path" in result.error


def test_tool_registry_valid_fixture_access():
    registry = build_recorded_tool_registry()
    result = registry.execute(
        "query_log_patterns",
        {
            "service": "payments",
            "incident_start": "2026-10-27T00:00:00Z",
            "incident_end": "2026-10-28T00:00:00Z",
        },
    )
    assert result.success
    assert isinstance(result.evidence_items, list)
    assert len(result.evidence_items) > 0


def test_validate_and_filter_hypotheses_drops_unsupported():
    vault = EvidenceVault()
    real_ev = EvidenceItem(
        id="ev-log-0",
        source_tool="query_log_patterns",
        evidence_type="log_pattern",
        content="payment.gateway.slow pattern observed 5 times",
    )
    vault.add(real_ev)

    candidates = [
        # Valid hypothesis citing real evidence
        {
            "hypothesis": "Payment gateway timeout causing latency spike",
            "confidence": 0.9,
            "evidence_refs": ["ev-log-0"],
            "reasoning": "Observed in logs",
        },
        # Invalid hypothesis citing empty evidence list
        {
            "hypothesis": "Database CPU pegged",
            "confidence": 0.8,
            "evidence_refs": [],
        },
        # Invalid hypothesis citing non-existent / fabricated evidence ID
        {
            "hypothesis": "Network switch packet drop",
            "confidence": 0.75,
            "evidence_refs": ["ev-fabricated-999"],
        },
        # Invalid hypothesis citing mix of valid and fabricated evidence
        {
            "hypothesis": "Downstream partner DNS outage",
            "confidence": 0.6,
            "evidence_refs": ["ev-log-0", "ev-fake-1"],
        },
    ]

    surviving = vault.validate_and_filter_hypotheses(candidates)
    assert len(surviving) == 1
    assert surviving[0].hypothesis == "Payment gateway timeout causing latency spike"
    assert surviving[0].confidence == 0.9
    assert surviving[0].evidence_refs == ["ev-log-0"]


def test_evidence_vault_ranks_hypotheses_by_confidence_descending():
    vault = EvidenceVault()
    vault.add(EvidenceItem(id="ev-1", source_tool="t", evidence_type="m", content="m1"))
    vault.add(EvidenceItem(id="ev-2", source_tool="t", evidence_type="m", content="m2"))

    candidates = [
        {"hypothesis": "Hypothesis B", "confidence": 0.45, "evidence_refs": ["ev-1"]},
        {"hypothesis": "Hypothesis A", "confidence": 0.95, "evidence_refs": ["ev-1"]},
        {"hypothesis": "Hypothesis C", "confidence": 0.70, "evidence_refs": ["ev-2"]},
    ]

    ranked = vault.validate_and_filter_hypotheses(candidates)
    assert len(ranked) == 3
    assert ranked[0].hypothesis == "Hypothesis A"
    assert ranked[1].hypothesis == "Hypothesis C"
    assert ranked[2].hypothesis == "Hypothesis B"


# ---------------------------------------------------------------------------
# 3. Investigation Loop & Resource Budget Enforcement
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_successful_multi_step_investigation_loop():
    mock_provider = MockProvider()

    # Turn 1: Model calls query_log_patterns
    mock_provider.add_response(
        ModelTurnResponse(
            content="Checking logs for payments service.",
            tool_calls=[
                ToolCallRequest(
                    call_id="call-1",
                    tool_name="query_log_patterns",
                    arguments={
                        "service": "payments",
                        "incident_start": "2026-10-27T08:16:07Z",
                        "incident_end": "2026-10-27T08:16:27Z",
                    },
                )
            ],
            prompt_tokens=50,
            completion_tokens=30,
            total_tokens=80,
        )
    )

    # Turn 2: Model calls query_metric_anomalies
    mock_provider.add_response(
        ModelTurnResponse(
            content="Now checking metric anomalies for payments.",
            tool_calls=[
                ToolCallRequest(
                    call_id="call-2",
                    tool_name="query_metric_anomalies",
                    arguments={"service": "payments"},
                )
            ],
            prompt_tokens=100,
            completion_tokens=30,
            total_tokens=130,
        )
    )

    # Turn 3: Model returns final conclusion citing verified evidence IDs
    final_output = json.dumps(
        {
            "summary": "Payments service latency is degraded due to payment gateway slowdown.",
            "hypotheses": [
                {
                    "hypothesis": "Upstream payment gateway slowdown exceeding 1.5s SLA",
                    "confidence": 0.95,
                    "evidenceRefs": ["ev-log-0", "ev-metric-0"],
                    "reasoning": "New payment.gateway.slow log events and p99 latency spiked to 2001ms.",
                }
            ],
        }
    )
    mock_provider.add_response(
        ModelTurnResponse(
            content=f"```json\n{final_output}\n```",
            tool_calls=[],
            prompt_tokens=150,
            completion_tokens=60,
            total_tokens=210,
        )
    )

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
        default_limits=AgentLimits(max_steps=5, timeout_seconds=10.0, max_tokens=1000),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="payments",
        incident_start="2026-10-27T08:16:07Z",
        incident_end="2026-10-27T08:16:27Z",
    )

    res = await loop.run(req)

    assert res.aiGenerated is True
    assert res.status == "completed"
    assert res.steps_taken == 2
    assert res.tokens_used == 420
    assert len(res.hypotheses) == 1
    assert res.hypotheses[0].hypothesis == "Upstream payment gateway slowdown exceeding 1.5s SLA"
    assert res.hypotheses[0].confidence == 0.95
    assert set(res.hypotheses[0].evidence_refs) == {"ev-log-0", "ev-metric-0"}
    assert len(res.evidence) >= 2


@pytest.mark.anyio
async def test_investigation_loop_repeated_tool_distinct_evidence_ids():
    """Task 2 regression: verify repeatedly calling the same evidence-producing tool
    results in distinct stored IDs, with both records available in vault and correctly cited.
    """
    mock_provider = MockProvider()

    # Turn 1: Model calls get_service_health -> yields ev-health-0
    mock_provider.add_response(
        ModelTurnResponse(
            content="First health check for checkout.",
            tool_calls=[
                ToolCallRequest(
                    call_id="call-h1",
                    tool_name="get_service_health",
                    arguments={"service": "checkout"},
                )
            ],
            total_tokens=40,
        )
    )

    # Turn 2: Model calls get_service_health again -> tool yields ev-health-0,
    # but vault stores it as ev-health-0-1 and agent loop sends that actual stored ID to model.
    mock_provider.add_response(
        ModelTurnResponse(
            content="Second health check for checkout.",
            tool_calls=[
                ToolCallRequest(
                    call_id="call-h2",
                    tool_name="get_service_health",
                    arguments={"service": "checkout"},
                )
            ],
            total_tokens=40,
        )
    )

    # Turn 3: Model cites both distinct stored IDs
    final_output = json.dumps(
        {
            "summary": "Both health checks confirmed checkout degradation.",
            "hypotheses": [
                {
                    "hypothesis": "Persistent checkout degradation across repeated checks",
                    "confidence": 0.92,
                    "evidenceRefs": ["ev-health-0", "ev-health-0-1"],
                    "reasoning": "Observed degraded status across two distinct checks",
                }
            ],
        }
    )
    mock_provider.add_response(
        ModelTurnResponse(
            content=f"```json\n{final_output}\n```",
            tool_calls=[],
            total_tokens=80,
        )
    )

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
        default_limits=AgentLimits(max_steps=5, timeout_seconds=10.0, max_tokens=2000),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="checkout",
        incident_start="2026-10-27T08:16:07Z",
    )

    res = await loop.run(req)

    assert res.status == "completed"
    assert res.steps_taken == 2
    assert len(res.evidence) == 2
    evidence_ids = [ev.id for ev in res.evidence]
    assert evidence_ids == ["ev-health-0", "ev-health-0-1"]
    assert all("checkout" in ev.content for ev in res.evidence)
    assert len(res.hypotheses) == 1
    assert res.hypotheses[0].evidence_refs == ["ev-health-0", "ev-health-0-1"]


@pytest.mark.anyio
async def test_step_limit_enforcement():
    # Configure mock provider to request a tool call endlessly
    mock_provider = MockProvider()
    for _ in range(10):
        mock_provider.add_response(
            ModelTurnResponse(
                content="Step request",
                tool_calls=[
                    ToolCallRequest(
                        call_id="call-step",
                        tool_name="get_service_health",
                        arguments={"service": "checkout"},
                    )
                ],
                total_tokens=20,
            )
        )

    # Set hard step limit of 3
    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
        default_limits=AgentLimits(max_steps=3, timeout_seconds=10.0, max_tokens=5000),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="checkout",
        incident_start="2026-10-27T08:16:07Z",
    )

    res = await loop.run(req)

    assert res.status == "step_limit_exceeded"
    assert res.steps_taken == 3
    assert "maximum limit of 3" in res.summary


@pytest.mark.anyio
async def test_wall_clock_timeout_enforcement():
    # Configure mock provider with artificial delay exceeding timeout
    mock_provider = MockProvider(
        artificial_delay_seconds=0.25,
    )
    mock_provider.add_response(
        ModelTurnResponse(
            content="Slow step",
            tool_calls=[
                ToolCallRequest(
                    call_id="slow-1",
                    tool_name="get_service_health",
                    arguments={"service": "payments"},
                )
            ],
            total_tokens=10,
        )
    )

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
        default_limits=AgentLimits(max_steps=5, timeout_seconds=0.10, max_tokens=1000),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="payments",
        incident_start="2026-10-27T08:16:07Z",
    )

    res = await loop.run(req)

    assert res.status == "timeout"
    assert "timeout" in res.summary.lower() or "timed out" in res.summary.lower()


@pytest.mark.anyio
async def test_token_budget_enforcement():
    mock_provider = MockProvider()
    # Turn 1 uses 300 tokens out of 400 budget
    mock_provider.add_response(
        ModelTurnResponse(
            content="Token burn turn 1",
            tool_calls=[
                ToolCallRequest(
                    call_id="burn-1",
                    tool_name="get_service_health",
                    arguments={"service": "payments"},
                )
            ],
            total_tokens=300,
        )
    )
    # Turn 2 uses 200 tokens, exceeding 400 total
    mock_provider.add_response(
        ModelTurnResponse(
            content="Token burn turn 2",
            tool_calls=[],
            total_tokens=200,
        )
    )

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
        default_limits=AgentLimits(max_steps=5, timeout_seconds=10.0, max_tokens=400),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="payments",
        incident_start="2026-10-27T08:16:07Z",
    )

    res = await loop.run(req)

    assert res.status == "token_budget_exhausted"
    assert res.tokens_used > 400
    assert "token budget" in res.summary.lower()


@pytest.mark.anyio
async def test_provider_error_graceful_recovery():
    mock_provider = MockProvider()
    mock_provider.add_response(RuntimeError("Ollama daemon disconnected"))

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="payments",
        incident_start="2026-10-27T08:16:07Z",
    )

    res = await loop.run(req)

    assert res.status == "provider_error"
    assert "Provider failure" in res.summary
    assert res.hypotheses == []


@pytest.mark.anyio
async def test_empty_evidence_and_no_hypotheses():
    mock_provider = MockProvider()
    # Model calls tool on service with no errors/anomalies (e.g. search service in baseline)
    mock_provider.add_response(
        ModelTurnResponse(
            content="Check search service logs",
            tool_calls=[
                ToolCallRequest(
                    call_id="call-s",
                    tool_name="query_log_patterns",
                    arguments={
                        "service": "non_existent_service",
                        "incident_start": "2026-10-27T08:16:07Z",
                        "incident_end": "2026-10-27T08:16:27Z",
                    },
                )
            ],
            total_tokens=40,
        )
    )
    # Model returns with no evidence cited
    mock_provider.add_response(
        ModelTurnResponse(
            content=json.dumps({"summary": "No patterns found.", "hypotheses": []}),
            tool_calls=[],
            total_tokens=30,
        )
    )

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="non_existent_service",
        incident_start="2026-10-27T08:16:07Z",
        incident_end="2026-10-27T08:16:27Z",
    )

    res = await loop.run(req)

    assert res.status == "no_evidence"
    assert res.hypotheses == []
    assert len(res.evidence) == 0


@pytest.mark.anyio
async def test_dropping_hypotheses_when_evidence_fabricated():
    mock_provider = MockProvider()
    # Turn 1: Valid tool call
    mock_provider.add_response(
        ModelTurnResponse(
            content="Check deploys",
            tool_calls=[
                ToolCallRequest(
                    call_id="dep-1",
                    tool_name="query_deploy_events",
                    arguments={"service": "checkout"},
                )
            ],
            total_tokens=50,
        )
    )
    # Turn 2: Returns one hallucinated hypothesis and one valid hypothesis
    mock_provider.add_response(
        ModelTurnResponse(
            content=json.dumps(
                {
                    "summary": "Checkout deploy analysis",
                    "hypotheses": [
                        {
                            "hypothesis": "Bad checkout deployment v1.0.1-broken",
                            "confidence": 0.90,
                            "evidence_refs": ["ev-deploy-0"],
                        },
                        {
                            "hypothesis": "Hallucinated DNS outage",
                            "confidence": 0.85,
                            "evidence_refs": ["ev-non-existent-99"],
                        },
                    ],
                }
            ),
            tool_calls=[],
            total_tokens=50,
        )
    )

    loop = AgentInvestigationLoop(
        provider=mock_provider,
        tool_registry=build_recorded_tool_registry(),
    )

    req = InvestigationRequest(
        evidence_bundle=EvidenceBundle(),
        service="checkout",
        incident_start="2026-10-27T08:16:07Z",
    )

    res = await loop.run(req)

    assert res.status == "completed"
    assert len(res.hypotheses) == 1
    assert res.hypotheses[0].hypothesis == "Bad checkout deployment v1.0.1-broken"


# ---------------------------------------------------------------------------
# 4. HTTP Endpoint Integration Tests (POST /investigate)
# ---------------------------------------------------------------------------

def test_api_investigate_successful(client):
    mock_provider = MockProvider()
    mock_provider.add_response(
        ModelTurnResponse(
            content="Investigating payments",
            tool_calls=[
                ToolCallRequest(
                    call_id="call-api-1",
                    tool_name="query_metric_anomalies",
                    arguments={"service": "payments"},
                )
            ],
            total_tokens=35,
        )
    )
    mock_provider.add_response(
        ModelTurnResponse(
            content=json.dumps(
                {
                    "summary": "Payments metric check completed.",
                    "hypotheses": [
                        {
                            "hypothesis": "High latency on payment authorization",
                            "confidence": 0.88,
                            "evidence_refs": ["ev-metric-0"],
                            "reasoning": "p99 latency 2001ms exceeds 1500ms threshold",
                        }
                    ],
                }
            ),
            tool_calls=[],
            total_tokens=45,
        )
    )

    app.dependency_overrides[get_investigation_provider] = lambda: mock_provider
    try:
        payload = {
            "service": "payments",
            "incidentStart": "2026-10-27T08:16:07Z",
            "incidentEnd": "2026-10-27T08:16:27Z",
            "evidenceBundle": {
                "incident": {"id": 3, "reference": "INC-3", "title": "Payments slow"},
                "metrics": [{
                    "metric": "latencyP95",
                    "serviceName": "Payments",
                    "points": [
                        {"timestamp": "2026-10-27T08:10:00Z", "value": 0.4},
                        {"timestamp": "2026-10-27T08:16:10Z", "value": 2.001},
                    ],
                }],
            },
        }
        response = client.post("/investigate", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["aiGenerated"] is True
        assert data["status"] == "completed"
        assert len(data["hypotheses"]) == 1
        assert data["hypotheses"][0]["evidenceRefs"] == ["ev-metric-0"]
        assert len(data["evidence"]) >= 1
        assert data["evidence"][0]["sourceTool"] == "query_metric_anomalies"
        assert data["stepsTaken"] == 1
        assert data["tokensUsed"] == 80
        assert "durationMs" in data
    finally:
        app.dependency_overrides.clear()


def test_api_investigate_validation_error(client):
    # Missing required 'incident_start' / 'incidentStart'
    response = client.post("/investigate", json={"service": "payments"})
    assert response.status_code == 422


def test_api_investigate_refuses_a_request_without_evidence(client):
    # A live incident is investigated only on the evidence the backend gathered, never on recordings.
    response = client.post("/investigate", json={"service": "payments", "incidentStart": "2026-10-27T08:16:07Z"})
    assert response.status_code == 422
    assert any(error["loc"][-1] == "evidenceBundle" for error in response.json()["detail"])


# ---------------------------------------------------------------------------
# 5. Environment Variable Limits Parsing, Safe Bounds & Validation
# ---------------------------------------------------------------------------

def test_agent_limits_env_parsing(monkeypatch):
    monkeypatch.setenv("AGENT_MAX_STEPS", "12")
    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "45.5")
    monkeypatch.setenv("AGENT_MAX_TOKENS", "8000")

    limits = AgentLimits.from_env()
    assert (limits.max_steps, limits.timeout_seconds, limits.max_tokens) == (12, 45.5, 8000)
    assert get_agent_timeout() == 45.5


def test_agent_limits_blank_env_keeps_defaults(monkeypatch):
    monkeypatch.setenv("AGENT_MAX_STEPS", "  ")
    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "")
    monkeypatch.delenv("AGENT_MAX_TOKENS", raising=False)

    assert AgentLimits.from_env() == AgentLimits()


def test_agent_limits_boundary_values(monkeypatch):
    # Min boundary
    monkeypatch.setenv("AGENT_MAX_STEPS", "1")
    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "0.1")
    monkeypatch.setenv("AGENT_MAX_TOKENS", "100")
    limits_min = AgentLimits.from_env()
    assert limits_min.max_steps == 1
    assert limits_min.timeout_seconds == 0.1
    assert limits_min.max_tokens == 100

    # Max boundary
    monkeypatch.setenv("AGENT_MAX_STEPS", "50")
    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "300.0")
    monkeypatch.setenv("AGENT_MAX_TOKENS", "100000")
    limits_max = AgentLimits.from_env()
    assert limits_max.max_steps == 50
    assert limits_max.timeout_seconds == 300.0
    assert limits_max.max_tokens == 100000


def test_agent_limits_invalid_env_rejected(monkeypatch):
    # Non-numeric values rejected
    monkeypatch.setenv("AGENT_MAX_STEPS", "invalid_number")
    with pytest.raises(ValueError, match="max_steps"):
        AgentLimits.from_env()

    monkeypatch.setenv("AGENT_MAX_STEPS", "2.5")
    with pytest.raises(ValueError, match="max_steps"):
        AgentLimits.from_env()

    monkeypatch.setenv("AGENT_MAX_STEPS", "5")
    for not_finite in ("not_a_float", "nan", "inf"):
        monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", not_finite)
        with pytest.raises(ValueError, match="timeout_seconds"):
            get_agent_timeout()

    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "15.0")
    monkeypatch.setenv("AGENT_MAX_TOKENS", "not_an_int")
    with pytest.raises(ValueError, match="max_tokens"):
        AgentLimits.from_env()


def test_agent_limits_out_of_bounds_rejected(monkeypatch):
    # Out of bounds steps (< 1 or > 50)
    monkeypatch.setenv("AGENT_MAX_STEPS", "0")
    with pytest.raises(Exception):
        AgentLimits.from_env()

    monkeypatch.setenv("AGENT_MAX_STEPS", "51")
    with pytest.raises(Exception):
        AgentLimits.from_env()

    # Out of bounds timeout (< 0.1 or > 300.0)
    monkeypatch.setenv("AGENT_MAX_STEPS", "5")
    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "0.0")
    with pytest.raises(Exception):
        AgentLimits.from_env()

    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "300.1")
    with pytest.raises(Exception):
        AgentLimits.from_env()

    # Out of bounds tokens (< 100 or > 100000)
    monkeypatch.setenv("AGENT_TIMEOUT_SECONDS", "15.0")
    monkeypatch.setenv("AGENT_MAX_TOKENS", "99")
    with pytest.raises(Exception):
        AgentLimits.from_env()

    monkeypatch.setenv("AGENT_MAX_TOKENS", "100001")
    with pytest.raises(Exception):
        AgentLimits.from_env()


# ---------------------------------------------------------------------------
# Limits checked between and within turns, and untrusted model output
# ---------------------------------------------------------------------------

from types import SimpleNamespace

import agent_loop
from agent_loop import _extract_investigation_output
from agent_tools import ToolDefinition, ToolResult


def test_create_validated_without_arguments_keeps_the_defaults():
    assert AgentLimits.create_validated() == AgentLimits()


def test_hypotheses_given_as_models_or_with_odd_values_are_checked_the_same_way():
    vault = EvidenceVault()
    vault.add(EvidenceItem(id="ev-log-0", source_tool="query_log_patterns", evidence_type="log_pattern",
                           content="payment.gateway.slow x12"))
    supported = RankedHypothesis(hypothesis="Gateway slow", confidence=0.4, evidence_refs=["ev-log-0"],
                                 reasoning="Slow gateway logs")
    fabricated = RankedHypothesis(hypothesis="Disk full", confidence=0.9, evidence_refs=["ev-made-up"])

    result = vault.validate_and_filter_hypotheses([
        supported,
        fabricated,
        {"hypothesis": "Pool exhausted", "confidence": "high", "evidenceRefs": ["ev-log-0"]},
        "Gateway slow",
        None,
    ])

    assert [(h.hypothesis, h.confidence) for h in result] == [("Gateway slow", 0.4), ("Pool exhausted", 0.0)]
    assert result[0].reasoning == "Slow gateway logs"


def test_model_output_that_is_not_the_expected_json_becomes_the_summary():
    assert _extract_investigation_output("") == ("Investigation completed.", [], [])
    assert _extract_investigation_output("  The gateway looks slow.  ") == ("The gateway looks slow.", [], [])
    assert _extract_investigation_output('{"summary": unquoted}') == ('{"summary": unquoted}', [], [])


def test_hypotheses_and_actions_of_the_wrong_type_are_ignored():
    content = json.dumps({"summary": "Gateway slow", "hypotheses": "the gateway", "suggestedActions": "restart"})

    assert _extract_investigation_output(content) == ("Gateway slow", [], [])


class FakeClock:
    """agent_loop's clock, moved only by the tools below."""

    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now


def registry_with_a_slow_tool(clock: FakeClock, seconds: float) -> ToolRegistry:
    def slow_tool():
        clock.now += seconds
        return ToolResult(tool_name="slow_tool", success=True, data={"took": seconds})

    registry = ToolRegistry()
    registry.register(ToolDefinition(name="slow_tool", description="Takes a while.",
                                     parameters_schema={"type": "object", "properties": {}}, func=slow_tool))
    return registry


def tool_turn(*names: str, tokens: int = 20) -> ModelTurnResponse:
    return ModelTurnResponse(
        tool_calls=[ToolCallRequest(call_id=f"call_{i}", tool_name=name, arguments={}) for i, name in enumerate(names)],
        finish_reason="tool_calls",
        total_tokens=tokens,
    )


def investigate(loop: AgentInvestigationLoop) -> InvestigationResult:
    request = InvestigationRequest(service="payments", incident_start="2026-11-08T15:22:37Z",
                                   evidence_bundle=EvidenceBundle())
    return asyncio.run(loop.run(request))


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(agent_loop, "time", SimpleNamespace(monotonic=fake.monotonic))
    return fake


def test_the_deadline_is_checked_before_the_next_model_turn(clock):
    provider = MockProvider(responses=[tool_turn("slow_tool"), ModelTurnResponse(content="never asked")])
    loop = AgentInvestigationLoop(provider, registry_with_a_slow_tool(clock, 10.0),
                                  AgentLimits.create_validated(timeout_seconds=5.0))

    result = investigate(loop)

    assert result.status == "timeout"
    assert result.summary == "Investigation exceeded wall-clock timeout of 5.0s."
    assert result.steps_taken == 1
    assert len(provider.call_history) == 1


def test_the_deadline_is_checked_before_each_tool_in_a_turn(clock):
    provider = MockProvider(responses=[tool_turn("slow_tool", "slow_tool")])
    loop = AgentInvestigationLoop(provider, registry_with_a_slow_tool(clock, 10.0),
                                  AgentLimits.create_validated(timeout_seconds=5.0))

    result = investigate(loop)

    assert result.status == "timeout"
    assert result.summary == "Investigation deadline exceeded during tool execution."
    assert result.steps_taken == 1


def test_the_step_limit_is_checked_before_each_tool_in_a_turn(clock):
    provider = MockProvider(responses=[tool_turn("slow_tool", "slow_tool", "slow_tool")])
    loop = AgentInvestigationLoop(provider, registry_with_a_slow_tool(clock, 0.1),
                                  AgentLimits.create_validated(max_steps=2))

    result = investigate(loop)

    assert result.status == "step_limit_exceeded"
    assert result.summary == "Investigation reached maximum limit of 2 steps."
    assert result.steps_taken == 2


def test_a_budget_used_exactly_stops_before_the_next_model_turn(clock):
    provider = MockProvider(responses=[tool_turn("slow_tool", tokens=100), ModelTurnResponse(content="never asked")])
    loop = AgentInvestigationLoop(provider, registry_with_a_slow_tool(clock, 0.1),
                                  AgentLimits.create_validated(max_tokens=100))

    result = investigate(loop)

    assert result.status == "token_budget_exhausted"
    assert result.summary == "Investigation exceeded maximum token budget of 100 tokens."
    assert result.tokens_used == 100
    assert len(provider.call_history) == 1
