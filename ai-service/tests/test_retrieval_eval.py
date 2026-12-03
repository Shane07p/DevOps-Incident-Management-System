
import httpx
import pytest

from retrieval_eval import (
    cosine_similarity,
    embed,
    evaluate,
    incident_text,
    precision_at_3,
    threshold_stats,
)


def test_cosine_identical():
    assert cosine_similarity([1, 2], [1, 2]) == pytest.approx(1.0)


def test_cosine_opposite():
    assert cosine_similarity([1, 0], [-1, 0]) == pytest.approx(-1.0)


def test_cosine_orthogonal():
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)


def test_cosine_zero_vector():
    assert cosine_similarity([0, 0], [1, 0]) == 0.0


def test_cosine_invalid_dimensions():
    with pytest.raises(ValueError):
        cosine_similarity([1, 2], [1])


def test_precision_at_3():
    result = precision_at_3(
        ["A", "B", "C"],
        ["A", "C"],
    )
    assert result == pytest.approx(2 / 3)


def test_full_template():
    incident = {
        "title": "Database outage",
        "summary": "Queries failed",
        "cause_category": "database",
        "fix": "Restarted database",
    }

    text = incident_text(incident, "full")

    assert "Database outage" in text
    assert "Queries failed" in text
    assert "database" in text
    assert "Restarted database" in text


def test_symptoms_service_template():
    incident = {
        "title": "API outage",
        "summary": "Requests timed out",
        "service_type": "api",
    }

    text = incident_text(incident, "symptoms_service")

    assert "API outage" in text
    assert "Requests timed out" in text
    assert "Service: api" in text


def test_embed_uses_shared_api(monkeypatch):
    monkeypatch.setattr(
        "retrieval_eval.AI_SERVICE_URL",
        "http://testserver",
    )

    def handler(request):
        assert request.url.path == "/embed"
        assert request.method == "POST"
        assert request.read() == (
            b'{"text":"example","kind":"query"}'
        )

        return httpx.Response(
            200,
            json={
                "embedding": [1.0, 0.0],
                "model": "nomic-embed-text",
            },
        )

    with httpx.Client(
        transport=httpx.MockTransport(handler)
    ) as client:
        assert embed(
            client, "example", "query"
        ) == [1.0, 0.0]


def test_evaluate_ranking_ties_and_top_three(monkeypatch):
    vectors = {
        "query": [1.0, 0.0],
        "A": [1.0, 0.0],
        "B": [0.8, 0.6],
        "C": [0.8, 0.6],
        "D": [0.0, 1.0],
    }

    def handler(request):
        import json

        body = json.loads(request.content)
        text = body["text"]

        return httpx.Response(
            200,
            json={
                "embedding": vectors[text],
                "model": "nomic-embed-text",
            },
        )

    monkeypatch.setattr(
        "retrieval_eval.AI_SERVICE_URL",
        "http://testserver",
    )

    incidents = [
        {"id": "D", "title": "D"},
        {"id": "C", "title": "C"},
        {"id": "B", "title": "B"},
        {"id": "A", "title": "A"},
    ]

    cases = [
        {
            "id": "TEST-1",
            "query": "query",
            "similar_incident_ids": ["A", "C"],
        }
    ]

    with httpx.Client(
        transport=httpx.MockTransport(handler)
    ) as client:
        average, results = evaluate(
            incidents,
            cases,
            "title",
            client,
        )

    assert len(results) == 1

    ranked_ids = [
        incident_id
        for incident_id, _ in results[0]["top_3"]
    ]

    assert ranked_ids == ["A", "B", "C"]

    assert results[0]["precision_at_3"] == pytest.approx(2 / 3)
    assert average == pytest.approx(2 / 3)


def test_threshold_stats():
    results = [
        {
            "case": "TEST-1",
            "top_3": [
                ("A", 0.90),
                ("B", 0.80),
                ("C", 0.70),
            ],
        }
    ]

    cases = [
        {
            "id": "TEST-1",
            "similar_incident_ids": ["A", "C"],
        }
    ]

    stats = threshold_stats(results, cases, 0.75)

    assert stats["accepted"] == 2
    assert stats["relevant"] == 1
    assert stats["precision"] == pytest.approx(0.5)


def test_threshold_stats_no_matches():
    results = [
        {
            "case": "TEST-1",
            "top_3": [("A", 0.60)],
        }
    ]

    cases = [
        {
            "id": "TEST-1",
            "similar_incident_ids": ["A"],
        }
    ]

    stats = threshold_stats(results, cases, 0.85)

    assert stats["accepted"] == 0
    assert stats["relevant"] == 0
    assert stats["precision"] is None


# ---------------------------------------------------------------------------
# Loading, templates, embedding checks, and the command line
# ---------------------------------------------------------------------------

import math
import runpy
import sys

import retrieval_eval


def embedding_service(vector_for, model="nomic-embed-text"):
    """A stand-in /embed endpoint: vector_for(body) gives the vector for one request."""
    import json as _json

    def handler(request):
        # json.dumps writes NaN as the bare token NaN, as a misbehaving model server would.
        body = {"embedding": vector_for(_json.loads(request.content)), "model": model}
        return httpx.Response(200, content=_json.dumps(body).encode(), headers={"Content-Type": "application/json"})

    return httpx.MockTransport(handler)


def test_load_jsonl_skips_blank_lines(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text('{"id": "A"}\n\n   \n{"id": "B"}\n', encoding="utf-8")

    assert retrieval_eval.load_jsonl(path) == [{"id": "A"}, {"id": "B"}]


def test_unknown_template_is_refused():
    with pytest.raises(ValueError, match="Unknown template: summary_only"):
        incident_text({"title": "Checkout down"}, "summary_only")


def test_embed_refuses_a_vector_from_another_model():
    transport = embedding_service(lambda body: [0.1, 0.2], model="all-minilm")

    with httpx.Client(transport=transport) as client:
        with pytest.raises(ValueError, match="Embedding model mismatch: expected nomic-embed-text, got all-minilm"):
            embed(client, "checkout latency", "query")


@pytest.mark.parametrize("vector", [[], [0.1, True], [0.1, math.nan], [0.1, "0.2"]])
def test_embed_refuses_an_invalid_vector(vector):
    with httpx.Client(transport=embedding_service(lambda body: vector)) as client:
        with pytest.raises(ValueError, match="Invalid embedding vector"):
            embed(client, "checkout latency", "query")


def test_evaluation_refuses_empty_datasets(tmp_path, monkeypatch):
    (tmp_path / "postmortems.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "test_set.jsonl").write_text('{"id": "TEST-1"}\n', encoding="utf-8")
    monkeypatch.setattr(retrieval_eval, "DATA_DIR", tmp_path)

    with pytest.raises(ValueError, match="Both datasets must contain records"):
        retrieval_eval.main()


def test_running_the_file_evaluates_every_template_against_the_datasets(monkeypatch, capsys):
    # Every document embeds to [1, 0] and every query to a vector at cosine 0.72 from it, so the thresholds
    # up to 0.70 accept every top-three match and the higher ones accept none.
    query_vector = [0.72, math.sqrt(1 - 0.72 ** 2)]
    calls = []

    def vector_for(body):
        calls.append(body["kind"])
        return [1.0, 0.0] if body["kind"] == "document" else query_vector

    real_client = httpx.Client
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    monkeypatch.setattr(httpx, "Client", lambda: real_client(transport=embedding_service(vector_for)))
    monkeypatch.setattr(sys, "argv", ["retrieval_eval.py"])

    runpy.run_path(retrieval_eval.__file__, run_name="__main__")

    out = capsys.readouterr().out
    incidents = len(retrieval_eval.load_jsonl(retrieval_eval.DATA_DIR / "postmortems.jsonl"))
    cases = len(retrieval_eval.load_jsonl(retrieval_eval.DATA_DIR / "test_set.jsonl"))
    assert f"Incidents: {incidents} | Test cases: {cases}" in out
    assert calls.count("document") == 3 * incidents
    assert calls.count("query") == 3 * cases
    for template in retrieval_eval.TEMPLATES:
        assert f"Mean Precision@3 ({template}):" in out
    assert out.count("Threshold 0.70: ") == 3
    assert f"/{3 * cases} accepted matches relevant, precision=" in out
    assert out.count("Threshold 0.75: 0/0 accepted matches relevant, precision=N/A") == 3
