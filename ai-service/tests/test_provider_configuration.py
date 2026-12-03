"""Provider selection, readiness and the authenticated demo boundary (D37)."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

import main
from providers import DEFAULT_GROQ_MODEL, GroqProvider, OllamaProvider


BACKEND_HEADERS = {"Authorization": "Bearer synthetic-backend-token", "X-Settle-Org-Id": "42"}
DRAFT = {"kind": "SUMMARY", "incident": {"id": 1, "reference": "INC-1", "title": "Demo checkout delay"}}
INVESTIGATION = {"service": "checkout", "incidentStart": "2026-12-03T11:00:00Z", "evidenceBundle": {}}


@pytest.fixture
def groq_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_API_KEY", "synthetic-groq-key")
    monkeypatch.setenv("AI_SERVICE_TOKEN", "synthetic-backend-token")
    monkeypatch.setenv("AI_DEMO_ORG_ID", "42")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("GROQ_BASE_URL", raising=False)


def stub_outbound(monkeypatch, handler):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(main.httpx, "AsyncClient", lambda: client)


def test_provider_defaults_to_ollama_with_the_existing_model(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("AGENT_MODEL", "custom-ollama:test")
    provider = main.get_investigation_provider()
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "custom-ollama:test"


def test_groq_selection_reuses_the_shared_client_and_accepts_a_model_override(groq_env, monkeypatch):
    with TestClient(main.app):
        provider = main.get_investigation_provider()
        assert isinstance(provider, GroqProvider)
        assert provider.model == DEFAULT_GROQ_MODEL
        assert provider._client is main.app.state.http_client
        monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-20b")
        assert main.get_investigation_provider().model == "openai/gpt-oss-20b"


@pytest.mark.parametrize("name", ["LLM_API_KEY", "AI_SERVICE_TOKEN", "AI_DEMO_ORG_ID"])
def test_groq_startup_requires_all_hosted_settings(groq_env, monkeypatch, name):
    monkeypatch.setenv(name, " ")
    with pytest.raises(RuntimeError, match=f"{name} must be set"):
        with TestClient(main.app):
            pytest.fail("The server started with incomplete Groq settings")


def test_groq_rejects_an_invalid_demo_org_id_at_startup(groq_env, monkeypatch):
    monkeypatch.setenv("AI_DEMO_ORG_ID", "0")
    with pytest.raises(RuntimeError, match="AI_DEMO_ORG_ID must be a positive organization ID"):
        with TestClient(main.app):
            pytest.fail("The server started with the root org as its demo org")


def test_unknown_provider_fails_at_startup(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "unknown")
    with pytest.raises(RuntimeError, match="LLM_PROVIDER must be ollama or groq"):
        with TestClient(main.app):
            pytest.fail("The server started with an unknown provider")


def test_groq_is_ready_without_ollama_and_still_reports_embedding_availability(groq_env, monkeypatch):
    requests = []

    def handle(request):
        requests.append(request.url.path)
        raise httpx.ConnectError("Ollama is offline")

    stub_outbound(monkeypatch, handle)
    with TestClient(main.app) as client:
        response = client.get("/ready")
        assert client.get("/health").status_code == 200

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["ollama"]["reachable"] is False
    assert response.json()["ollama"]["model_pulled"] is False
    assert requests == ["/api/tags"]


def test_ollama_routes_are_open_with_no_token_and_enforce_it_when_set(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.delenv("AI_SERVICE_TOKEN", raising=False)
    with TestClient(main.app) as client:
        assert client.post("/triage", json={"title": "Demo checkout delay"}).status_code == 200

        monkeypatch.setenv("AI_SERVICE_TOKEN", "synthetic-backend-token")
        for headers in ({}, {"Authorization": "Bearer wrong"}):
            response = client.post("/triage", headers=headers, json={"title": "Demo checkout delay"})
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"] == "Bearer"
        assert client.post("/triage", headers=BACKEND_HEADERS, json={"title": "Demo checkout delay"}).status_code == 200
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize(("path", "body"), [("/draft", DRAFT), ("/investigate", INVESTIGATION)])
@pytest.mark.parametrize("org_id", ["", "43"])
def test_groq_rejects_missing_or_wrong_org_before_any_model_request(groq_env, monkeypatch, path, body, org_id):
    stub_outbound(monkeypatch, lambda req: pytest.fail(f"Denied request reached outbound HTTP: {req.url.path}"))
    headers = {**BACKEND_HEADERS, "X-Settle-Org-Id": org_id}
    with TestClient(main.app) as client:
        assert client.post(path, headers={"X-Settle-Org-Id": "42"}, json=body).status_code == 401
        assert client.post(path, headers=headers, json=body).status_code == 403


def test_authenticated_demo_draft_calls_the_configured_chat_endpoint(groq_env, monkeypatch):
    url = "https://groq.example.test/openai/v1/chat/completions"
    monkeypatch.setenv("GROQ_BASE_URL", url)

    def handle(request):
        assert str(request.url) == url
        assert request.headers["Authorization"] == "Bearer synthetic-groq-key"
        assert "Demo checkout delay" in request.content.decode()
        return httpx.Response(200, json={
            "choices": [{"message": {"content": '{"text":"Demo checkout summary"}'}, "finish_reason": "stop"}],
        })

    stub_outbound(monkeypatch, handle)
    with TestClient(main.app) as client:
        response = client.post("/draft", headers=BACKEND_HEADERS, json=DRAFT)

    assert response.status_code == 200
    assert response.json()["text"] == "Demo checkout summary"


def test_demo_investigation_round_trips_a_tool_result_through_groq(groq_env, monkeypatch):
    seen = []

    def handle(request):
        body = json.loads(request.content)
        seen.append(body)
        if len(seen) == 1:
            assert any(t["function"]["name"] == "query_timeline_entries" for t in body["tools"])
            return httpx.Response(200, json={
                "choices": [{
                    "message": {"tool_calls": [{
                        "id": "demo-call-1", "type": "function",
                        "function": {"name": "query_timeline_entries", "arguments": "{}"},
                    }]},
                    "finish_reason": "tool_calls",
                }],
            })

        assistant, tool = body["messages"][-2:]
        assert assistant["tool_calls"][0]["id"] == "demo-call-1"
        assert assistant["tool_calls"][0]["function"]["arguments"] == "{}"
        assert tool["role"] == "tool"
        assert tool["tool_call_id"] == "demo-call-1"
        assert json.loads(tool["content"])["data"] == {"entries": []}
        return httpx.Response(200, json={
            "choices": [{
                "message": {"content": '{"summary":"No timeline entries were available."}'},
                "finish_reason": "stop",
            }],
        })

    stub_outbound(monkeypatch, handle)
    with TestClient(main.app) as client:
        response = client.post("/investigate", headers=BACKEND_HEADERS, json=INVESTIGATION)

    assert response.status_code == 200
    assert response.json()["summary"] == (
        "No timeline entries were available. No evidence was found during the investigation."
    )
    assert len(seen) == 2
