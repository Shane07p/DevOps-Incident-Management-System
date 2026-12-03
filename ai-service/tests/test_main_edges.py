"""Edges of the triage rules, the readiness check, and the shared HTTP client's lifecycle."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

import main
from log_patterns import find_log_patterns
from main import _classify_severity, _extract_service_hint, app


# --- Log patterns: lines without an event, and a pattern that neither is new nor spikes ---------------------

def test_log_patterns_skip_lines_without_an_event_and_steady_patterns():
    before = [{"timestamp": "2026-10-27T09:10:00Z", "service": "payments", "event": "payment.ok"}] * 3
    during = [{"timestamp": "2026-10-27T10:10:00Z", "service": "payments", "event": "payment.ok"}] * 3
    unnamed = [{"timestamp": "2026-10-27T10:20:00Z", "service": "payments"}]

    results = find_log_patterns(before + during + unnamed, "payments", "2026-10-27T10:00:00Z", "2026-10-27T11:00:00Z")

    assert results == []


# --- Severity: similar incidents that were mostly low severity do not raise it ------------------------------

def test_a_minority_of_high_severity_similar_incidents_does_not_suggest_sev2():
    similar = [{"severity": "SEV1"}, {"severity": "SEV3"}, {"severity": "SEV4"}]

    severity, _ = _classify_severity("Button colour is off", None, similar)

    assert severity != "SEV2"


# --- Service hint: org services in other shapes, and names matched to an org service -------------------------

def test_service_hint_ignores_malformed_org_services_and_matches_a_named_service():
    services = ["not a dict", {"id": "7", "name": "Payments"}, {"id": 1, "name": None}, {"id": 2, "name": "Payments"}]
    similar = [{"service": "payments"}, {"service": "Payments "}, {"service": {"id": None, "name": "x"}}]

    hint = _extract_service_hint(similar, services)

    assert hint is not None and hint.id == 2 and hint.name == "Payments"


def test_service_hint_drops_a_name_the_org_does_not_have():
    assert _extract_service_hint([{"service": "Search"}], [{"id": 2, "name": "Payments"}]) is None


def test_service_hint_without_org_services_keeps_the_most_common_name():
    hint = _extract_service_hint([{"service": "Search"}, {"service": ""}])

    assert hint is not None and hint.id is None and hint.name == "Search"


# --- Readiness: Ollama answering with an error status --------------------------------------------------------

def test_ready_reports_not_ready_when_ollama_answers_with_an_error():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_client.get.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = TestClient(app).get("/ready")

    assert response.status_code == 503
    assert response.json()["ollama"]["reachable"] is False


# --- The shared client: made at startup, closed at shutdown, and remade if it was closed -----------------------

def test_lifespan_opens_and_closes_the_shared_client():
    with TestClient(app):
        client = app.state.http_client
        assert not client.is_closed
    assert client.is_closed


def test_get_client_replaces_a_closed_client():
    closed = MagicMock(is_closed=True)
    app.state.http_client = closed

    fresh = asyncio.run(main._get_client())

    assert fresh is not closed and app.state.http_client is fresh
    asyncio.run(fresh.aclose())
