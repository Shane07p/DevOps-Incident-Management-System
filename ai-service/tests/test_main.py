"""
Tests for ai-service.

Validates:
  - GET  /health returns 200 instant liveness check
  - GET  /ready checks Ollama reachability and model pulled status
  - POST /embed returns 200 with embedding vector and model
      - kind support ("document" -> "search_document: ", "query" -> "search_query: ")
      - rejection of booleans, NaN, Inf, empty vectors
      - handles timeout, connection errors, bad URLs with 503
      - handles 500/malformed Ollama responses with 502
"""

from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest
from fastapi.testclient import TestClient

from main import app, get_ollama_timeout


@pytest.fixture(autouse=True)
def isolate_environment(monkeypatch):
    """Ensure tests run with predictable environment variables and no live Ollama calls."""
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    monkeypatch.setenv("OLLAMA_TIMEOUT", "10")
    yield
    # Safely clear shared Starlette State attributes after each test to prevent mock leakage.
    # Starlette's State delegates to an internal _state dict. Direct manipulation avoids
    # State.__delattr__ KeyError while ensuring clean isolation between tests.
    state_dict = getattr(app.state, "_state", None)
    if isinstance(state_dict, dict):
        state_dict.pop("http_client", None)
    else:
        try:
            delattr(app.state, "http_client")
        except (AttributeError, KeyError):
            pass
    app.dependency_overrides.clear()


client = TestClient(app)


# ---------------------------------------------------------------------------
# Health endpoint tests (Instant liveness)
# ---------------------------------------------------------------------------

def test_health_returns_200():
    response = client.get("/health")
    assert response.status_code == 200


def test_health_payload():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ai-service"
    assert data["version"] == "0.2.0"
    # /health is instant and independent of Ollama
    assert "ollama" not in data


# ---------------------------------------------------------------------------
# Ready endpoint tests (Ollama reachability + model pulled)
# ---------------------------------------------------------------------------

def test_ready_reports_ok_when_ollama_up_and_model_pulled():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "models": [{"name": "nomic-embed-text:latest"}]
    }
    mock_client.get.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.get("/ready")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["ollama"]["reachable"] is True
    assert data["ollama"]["model_pulled"] is True
    assert data["ollama"]["model"] == "nomic-embed-text"


def test_ready_reports_not_ready_when_model_not_pulled():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "models": [{"name": "llama3.2:1b"}]
    }
    mock_client.get.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.get("/ready")

    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "not_ready"
    assert data["ollama"]["reachable"] is True
    assert data["ollama"]["model_pulled"] is False


def test_ready_reports_not_ready_when_ollama_connection_fails():
    mock_client = AsyncMock()
    mock_client.get.side_effect = httpx.ConnectError("Failed to connect to Ollama")

    with patch("main._get_client", return_value=mock_client):
        response = client.get("/ready")

    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "not_ready"
    assert data["ollama"]["reachable"] is False
    assert data["ollama"]["model_pulled"] is False




def test_get_investigation_provider_reuses_lifespan_client(monkeypatch):
    """Ensure the provider reuses the FastAPI lifespan‑managed http client.
    The test injects a mock AsyncClient into ``app.state.http_client`` and
    verifies that ``OllamaProvider`` is constructed with that same instance.
    """
    from main import get_investigation_provider, app, OllamaProvider
    # Prepare a mock AsyncClient that reports not closed.
    mock_client = AsyncMock()
    mock_client.is_closed = False
    # Set state directly; the autouse isolate_environment fixture cleans up
    # app.state after each test, so no manual teardown is needed here.
    app.state.http_client = mock_client
    provider = get_investigation_provider()
    assert isinstance(provider, OllamaProvider)
    # The provider should reuse the injected client.
    assert getattr(provider, "_client", None) is mock_client


# ---------------------------------------------------------------------------
# Sprint 2: Ollama Embed Integration Tests (Issue #62)
# ---------------------------------------------------------------------------

def test_embed_returns_numeric_vector_on_success():
    mock_vector = [0.123, -0.456, 0.789, 0.0]
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "nomic-embed-text",
        "embeddings": [mock_vector],
    }
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Checkout service connection timeout"})
        assert response.status_code == 200
        data = response.json()

        assert data["embedding"] == mock_vector
        assert data["model"] == "nomic-embed-text"
        assert all(isinstance(x, (int, float)) for x in data["embedding"])
        mock_client.post.assert_called_once()


def test_embed_defaults_to_document_kind_and_prepends_prefix():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"embeddings": [[0.1, 0.2, 0.3]]}
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Service latency spiked on payments"})
        assert response.status_code == 200
        mock_client.post.assert_called_once()
        call_args, call_kwargs = mock_client.post.call_args
        body = call_kwargs["json"]
        assert body["model"] == "nomic-embed-text"
        assert body["input"] == "search_document: Service latency spiked on payments"


def test_embed_query_kind_prepends_search_query_prefix():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"embeddings": [[0.4, 0.5, 0.6]]}
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post(
            "/embed",
            json={"text": "checkout timeout", "kind": "query"},
        )
        assert response.status_code == 200
        mock_client.post.assert_called_once()
        _, call_kwargs = mock_client.post.call_args
        assert call_kwargs["json"]["input"] == "search_query: checkout timeout"


def test_embed_validation_error_on_invalid_kind():
    response = client.post("/embed", json={"text": "Hello", "kind": "unknown_kind"})
    assert response.status_code == 422


def test_embed_respects_custom_model_environment_variable(monkeypatch):
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "all-minilm")
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"embeddings": [[0.5, 0.6]]}
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Custom model test"})
        assert response.status_code == 200
        data = response.json()
        assert data["model"] == "all-minilm"
        _, call_kwargs = mock_client.post.call_args
        assert call_kwargs["json"]["model"] == "all-minilm"


def test_embed_handles_bad_ollama_url_gracefully(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:abc")
    response = client.post("/embed", json={"text": "Testing bad url"})
    assert response.status_code == 503
    assert "cannot reach ollama" in response.json()["detail"].lower()


def test_embed_validation_error_on_empty_text():
    response = client.post("/embed", json={"text": ""})
    assert response.status_code == 422


def test_embed_validation_error_on_missing_body():
    response = client.post("/embed", json={})
    assert response.status_code == 422


def test_embed_validation_error_on_invalid_text_type():
    response = client.post("/embed", json={"text": 12345})
    assert response.status_code == 422


def test_embed_handles_ollama_timeout_gracefully():
    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.TimeoutException("Read timed out")

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Some text"})
        assert response.status_code == 503
        assert "timed out" in response.json()["detail"].lower()


def test_embed_handles_ollama_connection_failure_gracefully():
    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.ConnectError("Failed to connect")

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Some text"})
        assert response.status_code == 503
        assert "cannot reach ollama" in response.json()["detail"].lower()


def test_embed_handles_ollama_error_status_gracefully():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Some text"})
        assert response.status_code == 502


def test_embed_handles_ollama_malformed_response_gracefully():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"unexpected_key": "unexpected_value"}
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Some text"})
        assert response.status_code == 502


@pytest.mark.parametrize("body", [[], None, "text"])
def test_embed_handles_ollama_non_object_response_gracefully(body):
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = body
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Some text"})
        assert response.status_code == 502


def test_embed_rejects_vector_with_booleans():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "nomic-embed-text",
        "embeddings": [[True, False, 0.5]],
    }
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Boolean vector test"})
        assert response.status_code == 502


def test_embed_rejects_vector_with_nan():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "nomic-embed-text",
        "embeddings": [[float("nan"), 0.5]],
    }
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "NaN vector test"})
        assert response.status_code == 502


def test_embed_rejects_vector_with_inf():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "nomic-embed-text",
        "embeddings": [[float("inf"), 0.5]],
    }
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Inf vector test"})
        assert response.status_code == 502


def test_embed_rejects_empty_vector():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "nomic-embed-text",
        "embeddings": [[]],
    }
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Empty vector test"})
        assert response.status_code == 502


def test_embed_rejects_legacy_embedding_key():
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "nomic-embed-text",
        "embedding": [0.1, 0.2, 0.3],
    }
    mock_client.post.return_value = mock_resp

    with patch("main._get_client", return_value=mock_client):
        response = client.post("/embed", json={"text": "Legacy key test"})
        assert response.status_code == 502


def test_get_ollama_timeout_validation(monkeypatch):
    monkeypatch.setenv("OLLAMA_TIMEOUT", "15.5")
    assert get_ollama_timeout() == 15.5

    monkeypatch.setenv("OLLAMA_TIMEOUT", "0")
    assert get_ollama_timeout() == 10.0

    monkeypatch.setenv("OLLAMA_TIMEOUT", "-5")
    assert get_ollama_timeout() == 10.0

    monkeypatch.setenv("OLLAMA_TIMEOUT", "inf")
    assert get_ollama_timeout() == 10.0

    monkeypatch.setenv("OLLAMA_TIMEOUT", "nan")
    assert get_ollama_timeout() == 10.0

    monkeypatch.setenv("OLLAMA_TIMEOUT", "invalid_string")
    assert get_ollama_timeout() == 10.0
