"""Tests for AI evaluation runner (Issue #252, Sprint 6).

Hermetic unit tests using scripted/mock providers and deterministic assertions.
No live Ollama instance required.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import ai_evaluation
from ai_evaluation import (
    DraftingAdversarialProvider,
    ScenarioEvaluatorProvider,
    _find_invented_ids,
    _load_scenario_bundle,
    check_cause_match,
    evaluate_ai2_scenarios,
    evaluate_ai3_drafting,
    evaluate_ai4_triage,
    format_markdown_report,
)
from drafting import DraftRequest, generate_draft, sanitize_draft_text
from main import _classify_severity
from providers import MockProvider, ModelTurnResponse

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
TRIAGE_EVAL_FILE = DATA_DIR / "triage_eval_set.jsonl"


# ---------------------------------------------------------------------------
# AI-4 Triage: Unit Tests (Scoring PR #283's POST /triage)
# ---------------------------------------------------------------------------

class TestTriageClassifier:
    """Deterministic rule-based severity classification tests using PR #283's classifier."""

    def test_sev1_total_outage(self):
        sev, _ = _classify_severity("Payment gateway total outage", "All payments down globally.", [])
        assert sev == "SEV1"

    def test_sev1_data_loss(self):
        sev, _ = _classify_severity("Data loss in production database", "Customer orders unrecoverable.", [])
        assert sev == "SEV1"

    def test_sev2_elevated_latency(self):
        sev, _ = _classify_severity("Elevated latency on checkout", "Response times increased to 2400ms.", [])
        assert sev == "SEV2"

    def test_sev2_timeout(self):
        sev, _ = _classify_severity("Checkout transaction timeout", "Database queries timing out under load.", [])
        assert sev == "SEV2"

    def test_sev3_intermittent(self):
        sev, _ = _classify_severity("Intermittent errors on secondary endpoint", "Some users see occasional errors.", [])
        assert sev == "SEV3"

    def test_sev3_one_region(self):
        sev, _ = _classify_severity("One region partial slowdown", "Minority of users affected in Frankfurt.", [])
        assert sev == "SEV3"

    def test_sev4_cosmetic(self):
        sev, _ = _classify_severity("Cosmetic issue with logo alignment", "Wordmark offset by 4px in dark mode.", [])
        assert sev == "SEV4"

    def test_sev4_typo(self):
        sev, _ = _classify_severity("Typo in error message tooltip", "Tooltip text reads verfication instead of verification.", [])
        assert sev == "SEV4"

    def test_similar_incidents_escalation(self):
        similar = [{"severity": "SEV1"}, {"severity": "SEV2"}, {"severity": "SEV3"}]
        sev, reason = _classify_severity("Uncertain performance observation", "Details are unclear.", similar)
        assert sev == "SEV2"
        assert "high-severity" in reason


class TestTriageEvalDataset:
    """Validates the labelled evaluation dataset and PR #283 POST /triage scoring."""

    def test_triage_eval_set_exists(self):
        assert TRIAGE_EVAL_FILE.exists(), "triage_eval_set.jsonl missing"

    def test_triage_eval_set_has_required_fields(self):
        with TRIAGE_EVAL_FILE.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                item = json.loads(line)
                assert "id" in item
                assert "title" in item
                assert "severity" in item
                assert item["severity"] in ("SEV1", "SEV2", "SEV3", "SEV4")

    def test_triage_scoring_runs_deterministically(self):
        """Evaluation runner scores PR #283's POST /triage across all 25 labelled cases."""
        result = evaluate_ai4_triage(TRIAGE_EVAL_FILE)
        assert result["feature"] == "AI-4"
        assert result["total_cases"] == 25
        assert result["exact_matches"] == 11
        assert "per_severity" in result
        for sev in ("SEV1", "SEV2", "SEV3", "SEV4"):
            assert sev in result["per_severity"]
            assert result["per_severity"][sev]["total"] > 0


# ---------------------------------------------------------------------------
# AI-2: Scenario Fixture Loading & Scripted End-to-End Pipeline Unit Tests
# ---------------------------------------------------------------------------

class TestScenarioFixturesAndPipeline:
    """Verifies all 5 scenario fixtures load fault logs/metrics/deploys cleanly."""

    def test_all_five_scenario_bundles_load_fault_signals(self):
        expected_log_substr = {
            "SCN-01": "payment.gateway.slow",
            "SCN-02": "checkout.transaction_failed",
            "SCN-03": "checkout.null_pointer_exception",
            "SCN-04": "queue.paused",
            "SCN-05": "ssl.cert_expiring",
        }
        for sid, needle in expected_log_substr.items():
            bundle, fault_started_at = _load_scenario_bundle(sid, "payments", "Fault test")
            assert fault_started_at
            assert len(bundle.logs) > 0, f"{sid} loaded no logs"
            assert any(needle in (log.get("message") or "") for log in bundle.logs), (
                f"{sid} missing expected fault log '{needle}'"
            )
            assert len(bundle.metrics) > 0, f"{sid} loaded no metrics"
            for m in bundle.metrics:
                assert len(m["points"]) == 2, f"{sid} metric {m['metric']} should have baseline + fault points"
            if sid == "SCN-03":
                assert len(bundle.deploys) == 1
                assert bundle.deploys[0]["version"] == "v1.0.1-broken"

    def test_scenario_evaluator_scripted_turn_1(self):
        scenario = {
            "scenario_id": "SCN-01",
            "service": "payments",
            "what_it_breaks": "Slow gateway",
            "real_cause": "Gateway latency",
            "ai_first_hypothesis": "Payment gateway latency degradation.",
        }
        provider = ScenarioEvaluatorProvider(scenario)
        resp = asyncio.run(provider.generate(messages=[], tools=[]))
        assert len(resp.tool_calls) == 3
        assert resp.tool_calls[0].tool_name == "query_log_patterns"

    def test_ai2_evaluation_pipeline_with_scripted_provider(self):
        """Hermetic end-to-end check of evaluate_ai2_scenarios using ScenarioEvaluatorProvider."""
        result = asyncio.run(evaluate_ai2_scenarios(use_mock=True, timeout_seconds=10.0))
        assert result["feature"] == "AI-2"
        assert result["provider"] == "mock"
        assert result["total_scenarios"] == 5
        assert result["top_1_matches"] == 5
        for sc in result["scenarios"]:
            assert sc["status"] == "completed"
            assert sc["top_1_match"] is True
            assert sc["evidence_citations"] >= 1


# ---------------------------------------------------------------------------
# AI-3 Drafting: Sanitization, Regex Detection & Scripted Pipeline Tests
# ---------------------------------------------------------------------------

class TestDraftingSanitization:
    """Test that the sanitizer strips fabricated IDs and keeps real ones."""

    def test_keeps_real_inc_ref(self):
        text = sanitize_draft_text(
            "Incident INC-42 was resolved quickly.",
            allowed_inc_refs={"INC-42"},
            allowed_inc_nums={"42"},
            allowed_entry_ids=set(),
        )
        assert "INC-42" in text

    def test_strips_fabricated_inc_ref(self):
        text = sanitize_draft_text(
            "Incident INC-999 was a major problem.",
            allowed_inc_refs={"INC-42"},
            allowed_inc_nums={"42"},
            allowed_entry_ids=set(),
        )
        assert "INC-999" not in text

    def test_keeps_real_entry_ref(self):
        text = sanitize_draft_text(
            "As noted in entry #10, the issue persisted.",
            allowed_inc_refs=set(),
            allowed_inc_nums=set(),
            allowed_entry_ids={"10"},
        )
        assert "entry #10" in text

    def test_strips_fabricated_entry_ref(self):
        text = sanitize_draft_text(
            "As noted in entry #999, the issue persisted.",
            allowed_inc_refs=set(),
            allowed_inc_nums=set(),
            allowed_entry_ids={"10"},
        )
        assert "entry #999" not in text
        assert "999" not in text

    def test_find_invented_ids_catches_arbitrary_hallucinations(self):
        req = DraftRequest(
            kind="SUMMARY",
            incident={"id": 42, "number": 42, "reference": "INC-42", "title": "Gateway timeout"},
            timeline=[{"id": 1, "details": "Created"}],
        )
        leaked = _find_invented_ids("See INC-42, INC-123, incident #55, entry #1, and entry #88.", req)
        assert "INC-123" in leaked
        assert "incident #55" in leaked
        assert "entry #88" in leaked
        assert "INC-42" not in leaked
        assert "entry #1" not in leaked


def test_drafting_adversarial_scripted():
    provider = DraftingAdversarialProvider(kind="SUMMARY")
    resp = asyncio.run(provider.generate(messages=[], tools=[]))
    assert "INC-999" in resp.content
    assert "entry #999" in resp.content


def test_ai3_evaluation_pipeline_with_scripted_provider():
    """Hermetic end-to-end check of evaluate_ai3_drafting using DraftingAdversarialProvider."""
    result = asyncio.run(evaluate_ai3_drafting(use_mock=True))
    assert result["feature"] == "AI-3"
    assert result["provider"] == "mock"
    assert result["total_draft_evaluations"] == 3
    assert result["checklist_passed_count"] == 3
    assert result["fabricated_id_leak_rate"] == 0.0
    assert result["mean_latency_ms"] >= 0.0


def test_ai3_evaluation_uses_current_drafting_context():
    payloads = []

    class RecordingProvider(DraftingAdversarialProvider):
        async def generate(self, messages, tools, **kwargs):
            assert "unconfirmed AI hypotheses" in messages[0]["content"]
            payloads.append(json.loads(messages[1]["content"]))
            return await super().generate(messages, tools, **kwargs)

    result = asyncio.run(evaluate_ai3_drafting(provider_factory=RecordingProvider))

    assert result["provider"] == "custom"
    assert [payload["kind"] for payload in payloads] == ["SUMMARY", "STATUS_UPDATE", "POSTMORTEM"]
    for payload in payloads:
        assert "acceptedHypotheses" not in payload
        assert set(payload["hypotheses"][0]) == {"rank", "title", "confidence"}
        assert set(payload["followUps"][0]) == {"title", "kind", "owner", "dueDate", "status"}
        assert payload["acceptedActions"]


def test_draft_postmortem_structure():
    """Generate a POSTMORTEM draft and verify all six sections are populated."""
    provider = MockProvider(responses=[
        ModelTurnResponse(
            content=json.dumps({
                "text": "Postmortem for INC-42.",
                "postmortem": {
                    "summary": "INC-42 caused checkout 500s.",
                    "impact": "80% of transactions affected.",
                    "rootCause": "Faulty deploy.",
                    "resolution": "Rolled back to stable.",
                    "wentWell": "Fast detection.",
                    "wentBadly": "No smoke test.",
                },
            }),
            total_tokens=50,
        ),
    ])

    req = DraftRequest(
        kind="POSTMORTEM",
        incident={"id": 42, "number": 42, "reference": "INC-42", "title": "Checkout 500", "severity": "SEV2", "status": "RESOLVED"},
        timeline=[{"id": 1, "details": "Incident created"}],
    )
    res = asyncio.run(generate_draft(request=req, provider=provider))
    assert res.kind == "POSTMORTEM"
    assert res.postmortem is not None
    pm = res.postmortem
    assert pm.summary
    assert pm.impact
    assert pm.root_cause
    assert pm.resolution
    assert pm.went_well
    assert pm.went_badly


def test_draft_rejects_fabricated_ids():
    """Adversarial provider that injects INC-999 and entry #999 must have them stripped."""
    provider = MockProvider(responses=[
        ModelTurnResponse(
            content=json.dumps({
                "text": "INC-42 matches INC-999 and entry #999, confirmed by entry #1.",
            }),
            total_tokens=30,
        ),
    ])

    req = DraftRequest(
        kind="SUMMARY",
        incident={"id": 42, "number": 42, "reference": "INC-42", "title": "Gateway timeout"},
        timeline=[{"id": 1, "details": "Incident created for INC-42"}],
    )
    res = asyncio.run(generate_draft(request=req, provider=provider))
    assert "INC-42" in res.text
    assert "entry #1" in res.text
    assert "INC-999" not in res.text
    assert "entry #999" not in res.text


# ---------------------------------------------------------------------------
# AI-2 Cause Matching & Markdown Formatter Tests
# ---------------------------------------------------------------------------

class TestCauseMatching:
    """Test that check_cause_match identifies correct root causes for each scenario."""

    def test_scn01_payment_latency(self):
        assert check_cause_match("SCN-01", "Payment gateway latency degradation.")

    def test_scn02_database_deadlock(self):
        assert check_cause_match("SCN-02", "Database transaction deadlocks are causing checkout failures.")

    def test_scn03_bad_deploy(self):
        assert check_cause_match("SCN-03", "A recent checkout deployment introduced a regression.")

    def test_scn04_worker_paused(self):
        assert check_cause_match("SCN-04", "The order fulfillment worker is stalled or paused.")

    def test_scn05_cert_expiry(self):
        assert check_cause_match("SCN-05", "Payment gateway TLS certificate expiry.")

    def test_wrong_cause_rejected(self):
        assert not check_cause_match("SCN-01", "The queue worker is paused.")


def test_format_markdown_report_handles_partial_results():
    ai4 = evaluate_ai4_triage(TRIAGE_EVAL_FILE)
    md = format_markdown_report({"ai4": ai4}, "qwen2.5:0.5b", "abc1234", "2026-11-19")
    assert "AI-4: Triage Severity Classification" in md
    assert "11/25" in md
    assert "abc1234" in md
    assert "No live Ollama result is recorded" in md
    assert "Model evaluated:" not in md


def test_scripted_ai2_report_does_not_claim_live_model_accuracy():
    ai2 = asyncio.run(evaluate_ai2_scenarios(use_mock=True, timeout_seconds=10.0))
    md = format_markdown_report({"ai2": ai2}, "qwen2.5:0.5b", "abc1234", "2026-11-20")

    assert "ScenarioEvaluatorProvider" in md
    assert "Scripted cause-match check" in md
    assert "5/5" in md
    assert "No live Ollama result is recorded" in md
    assert "Top-1 Cause Accuracy" not in md
    assert "were run against live" not in md


def test_scripted_ai3_report_identifies_the_adversarial_provider():
    ai3 = asyncio.run(evaluate_ai3_drafting(use_mock=True))
    md = format_markdown_report({"ai3": ai3}, "qwen2.5:0.5b", "abc1234", "2026-11-20")

    assert "scripted DraftingAdversarialProvider" in md
    assert "3/3" in md
    assert "No live Ollama result is recorded" in md
    assert "against `OllamaProvider`" not in md


def test_scripted_cli_does_not_call_cause_matching_model_accuracy(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["ai_evaluation.py", "--eval", "ai2", "--use-mock"])
    ai_evaluation.main()
    output = capsys.readouterr().out

    assert "ScenarioEvaluatorProvider" in output
    assert "5/5" in output
    assert "accuracy" not in output.lower()


# ---------------------------------------------------------------------------
# Helpers, fixture loading edge cases, live-provider paths, report and CLI
# ---------------------------------------------------------------------------

import runpy
import sys
from types import SimpleNamespace

import httpx
import pytest
import yaml

from providers import OllamaProvider

SCENARIOS_FILE = DATA_DIR / "scenarios.yaml"
FIXTURES_DIR = DATA_DIR / "fixtures" / "scenarios"


def stand_in_ollama(answer_for):
    """A stand-in Ollama /api/chat: answer_for(request body) gives the assistant message."""
    sent = []

    def handle(request):
        body = json.loads(request.content)
        sent.append((str(request.url), body))
        return httpx.Response(200, json={"message": answer_for(body), "prompt_eval_count": 10, "eval_count": 5})

    return sent, httpx.MockTransport(handle)


@pytest.fixture
def live_ollama(monkeypatch):
    """Route the evaluation's OllamaProvider to a stand-in; returns (install, built providers)."""
    built = []
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")

    def install(transport):
        def provider(base_url, model):
            built.append((base_url, model))
            return OllamaProvider(base_url=base_url, model=model, http_client=httpx.AsyncClient(transport=transport))

        monkeypatch.setattr(ai_evaluation, "OllamaProvider", provider)

    return install, built


def scenarios_file(tmp_path, *scenario_ids):
    data = yaml.safe_load(SCENARIOS_FILE.read_text(encoding="utf-8"))
    data["scenarios"] = [s for s in data["scenarios"] if s["scenario_id"] in scenario_ids]
    path = tmp_path / "scenarios.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


class TestHelpers:
    def test_git_commit_is_read_from_git(self, monkeypatch):
        monkeypatch.setattr(ai_evaluation, "subprocess",
                            SimpleNamespace(run=lambda *args, **kwargs: SimpleNamespace(stdout="abc1234\n")))
        assert ai_evaluation._detect_git_commit() == "abc1234"

    def test_git_commit_is_unknown_when_git_says_nothing(self, monkeypatch):
        monkeypatch.setattr(ai_evaluation, "subprocess",
                            SimpleNamespace(run=lambda *args, **kwargs: SimpleNamespace(stdout="  \n")))
        assert ai_evaluation._detect_git_commit() == "unknown"

    def test_git_commit_is_unknown_without_git(self, monkeypatch):
        def no_git(*args, **kwargs):
            raise FileNotFoundError("git")

        monkeypatch.setattr(ai_evaluation, "subprocess", SimpleNamespace(run=no_git))
        assert ai_evaluation._detect_git_commit() == "unknown"

    def test_shift_timestamp(self):
        assert ai_evaluation._shift_iso_timestamp("2026-11-08T15:22:37Z", 60) == "2026-11-08T15:23:37+00:00"
        assert ai_evaluation._shift_iso_timestamp("not a time", 60) == "not a time"

    def test_numeric_metric_extraction(self):
        assert ai_evaluation._extract_numeric_metric(True) is None
        assert ai_evaluation._extract_numeric_metric("5") is None
        assert ai_evaluation._extract_numeric_metric({"p99": True, "p50": 3}) == 3.0
        assert ai_evaluation._extract_numeric_metric({"unit": "ms"}) is None

    def test_log_messages(self):
        fmt = ai_evaluation._format_log_message
        assert fmt({"event": "deploy.event", "details": {"version": "v2", "service": "payments"}}) == (
            "deploy.event: Deployed v2 to payments")
        assert fmt({"event": "deploy.event", "details": {"version": "v2"}}) == "deploy.event: Deployed v2 to service"
        assert fmt({"event": "deploy.event", "details": {"service": "payments"}}) == "deploy.event"
        assert fmt({"event": "queue.paused", "details": "worker stopped"}) == "queue.paused"
        assert fmt({"details": {"error": " boom "}}) == "boom"

    def test_recorded_deploy_log_keeps_its_own_message(self):
        line = next(line for line in (FIXTURES_DIR / "SCN-03" / "logs.jsonl").read_text(encoding="utf-8").splitlines()
                    if '"deploy.event"' in line)
        assert ai_evaluation._format_log_message(json.loads(line)) == (
            "deploy.event: Deployed v1.0.1-broken to checkout service")

    def test_unknown_scenario_never_matches(self):
        assert not check_cause_match("SCN-99", "Payment gateway latency degradation.")


def test_scripted_provider_cites_only_evidence_ids_it_can_read():
    scenario = {"scenario_id": "SCN-04", "service": "order-fulfillment", "real_cause": "Paused worker",
                "ai_first_hypothesis": "The order fulfillment worker is paused."}
    provider = ScenarioEvaluatorProvider(scenario)
    asyncio.run(provider.generate(messages=[], tools=[]))
    messages = [
        {"role": "tool", "content": "not json"},
        {"role": "tool", "content": json.dumps({"evidence": [{"id": "ev-log-0"}, "ev-text", {"content": "no id"}]})},
        {"role": "user", "content": json.dumps({"evidence": [{"id": "ev-user"}]})},
    ]

    final = json.loads(asyncio.run(provider.generate(messages=messages, tools=[])).content)

    assert final["hypotheses"][0]["evidenceRefs"] == ["ev-log-0"]


class TestScenarioBundleLoading:
    def test_an_empty_scenario_directory_gives_an_empty_bundle(self, tmp_path):
        (tmp_path / "SCN-X").mkdir()

        bundle, fault_started_at = _load_scenario_bundle("SCN-X", "payments", "Nothing recorded", fixtures_dir=tmp_path)

        assert fault_started_at == "2026-11-11T10:00:00+00:00"
        assert bundle.incident["id"] == 1
        assert (bundle.logs, bundle.metrics, bundle.deploys) == ([], [], [])

    def test_logs_before_the_fault_are_used_when_none_follow_it(self, tmp_path):
        scen_dir = tmp_path / "SCN-01"
        scen_dir.mkdir()
        recorded = (FIXTURES_DIR / "SCN-01" / "logs.jsonl").read_text(encoding="utf-8").splitlines()
        (scen_dir / "logs.jsonl").write_text("\n".join(recorded[:20]) + "\n\n", encoding="utf-8")
        (scen_dir / "metadata.json").write_text(json.dumps({"fault_started_at": "2027-01-01T00:00:00+00:00"}),
                                                encoding="utf-8")
        (scen_dir / "metrics.json").write_text(json.dumps({
            "baseline": {"only_fault": "n/a", "neither": "n/a", "only_baseline": 4},
            "fault": {"only_fault": 9, "neither": {"unit": "ms"}, "only_baseline": "n/a"},
        }), encoding="utf-8")
        (scen_dir / "deploy_events.json").write_text(json.dumps({"service": "payments"}), encoding="utf-8")

        bundle, _ = _load_scenario_bundle("SCN-01", "payments", "Slow gateway", fixtures_dir=tmp_path)

        assert len(bundle.logs) == 20
        assert {m["metric"]: [p["value"] for p in m["points"]] for m in bundle.metrics} == {
            "only_fault": [9.0], "only_baseline": [4.0]}
        assert bundle.deploys == []

    def test_deploy_records_fill_missing_fields(self, tmp_path):
        scen_dir = tmp_path / "SCN-03"
        scen_dir.mkdir()
        (scen_dir / "metadata.json").write_text(json.dumps({"fault_started_at": "2026-11-08T15:22:51+00:00"}),
                                                encoding="utf-8")
        (scen_dir / "deploy_events.json").write_text(json.dumps(["not a deploy", {"deployed_at": "2026-11-08T15:20:00"}]),
                                                     encoding="utf-8")

        bundle, _ = _load_scenario_bundle("SCN-03", "checkout", "Bad deploy", fixtures_dir=tmp_path)

        assert bundle.deploys == [{"id": 2, "service": "checkout", "version": "v1.0.1", "commit": "abc1234",
                                   "author": "ci-bot", "deployedAt": "2026-11-08T15:20:00"}]


class TestAi2Providers:
    def test_a_custom_provider_without_hypotheses_matches_nothing(self):
        result = asyncio.run(evaluate_ai2_scenarios(provider_override=MockProvider(), timeout_seconds=10.0))

        assert result["provider"] == "custom"
        assert result["top_1_matches"] == 0
        assert all(s["generated_top_hypothesis"] == "" and s["confidence"] == 0.0 for s in result["scenarios"])

    def test_the_live_path_runs_the_agent_through_ollama(self, tmp_path, live_ollama):
        install, built = live_ollama

        def answer(body):
            if not any(m["role"] == "tool" for m in body["messages"]):
                return {"role": "assistant", "content": "",
                        "tool_calls": [{"function": {"name": "query_log_patterns", "arguments": {"service": "payments"}}}]}
            return {"role": "assistant", "content": json.dumps({
                "summary": "Payments are slow.",
                "hypotheses": [{"hypothesis": "Payment gateway latency from the slow bank gateway.",
                                "confidence": 0.8, "evidenceRefs": ["ev-log-0"]}],
            })}

        sent, transport = stand_in_ollama(answer)
        install(transport)

        result = asyncio.run(evaluate_ai2_scenarios(scenarios_path=scenarios_file(tmp_path, "SCN-01"),
                                                    model="test-model", timeout_seconds=10.0))

        assert built == [("http://ollama.test:11434", "test-model")]
        assert {url for url, _ in sent} == {"http://ollama.test:11434/api/chat"}
        assert all(body["model"] == "test-model" for _, body in sent)
        assert result["provider"] == "ollama"
        assert result["top_1_matches"] == 1
        assert result["scenarios"][0]["evidence_citations"] == 1
        assert result["scenarios"][0]["tokens_used"] == 30

        md = format_markdown_report({"ai2": result}, "test-model", "abc1234", "2026-12-02")
        assert "Live model for sections marked live: `test-model` via `OllamaProvider`." in md
        assert "Top-1 Cause Accuracy:** 1/1" in md
        assert "live OllamaProvider" in md
        assert "Demo fixtures are a small sample" in md


class TestAi3Providers:
    def test_a_failing_provider_fails_every_checklist(self):
        result = asyncio.run(evaluate_ai3_drafting(
            provider_factory=lambda kind: MockProvider(responses=[RuntimeError("model down")])))

        assert result["checklist_passed_count"] == 0
        for draft in result["drafts"]:
            assert draft["checklist_passed"] is False
            assert draft["valid_structure"] is False
            assert draft["error"] == "503: AI drafting service is unavailable right now."
            assert draft["text_sample"] == ""

    def test_drafts_without_references_or_sections_fail_their_checks(self):
        def provider(kind):
            # A summary that cites nothing real, and a postmortem with no sections at all.
            text = "Status unknown." if kind != "POSTMORTEM" else "{}"
            return MockProvider(responses=[ModelTurnResponse(content=json.dumps({"text": text}))])

        result = asyncio.run(evaluate_ai3_drafting(provider_factory=provider))
        md = format_markdown_report({"ai3": result}, "m", "abc1234", "2026-12-02")

        assert [d["checklist_passed"] for d in result["drafts"]] == [False, False, False]
        assert result["drafts"][2]["valid_structure"] is False
        assert "custom provider (not classified as a live model run)" in md
        assert "| `SUMMARY` | No | Yes (0 leaked) | Yes |" in md
        assert "| `POSTMORTEM` | No | Yes (0 leaked) | No |" in md

    def test_the_live_path_drafts_through_ollama(self, live_ollama):
        install, built = live_ollama

        def answer(body):
            kind = json.loads(body["messages"][1]["content"])["kind"]
            if kind == "POSTMORTEM":
                return {"role": "assistant", "content": json.dumps({"text": "Postmortem for INC-42.", "postmortem": {
                    "summary": "INC-42 slowed payments.", "impact": "Checkout waited.", "rootCause": "Pool exhausted.",
                    "resolution": "Rolled back per entry #2.", "wentWell": "Fast page.", "wentBadly": "No alert."}})}
            return {"role": "assistant", "content": json.dumps({"text": (
                "INC-42: payment gateway latency stays elevated; the gateway connection pool is under review "
                "and the rollback in entry #2 is in progress.")})}

        sent, transport = stand_in_ollama(answer)
        install(transport)

        result = asyncio.run(evaluate_ai3_drafting(model="test-model", timeout_seconds=5.0))

        assert built == [("http://ollama.test:11434", "test-model")] * 3
        assert len(sent) == 3
        assert result["provider"] == "ollama"
        assert result["checklist_passed_count"] == 3
        assert result["drafts"][0]["text_sample"].endswith("...")


class TestAi4Dataset:
    def test_a_missing_dataset_is_an_error(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="Triage evaluation dataset not found"):
            evaluate_ai4_triage(tmp_path / "missing.jsonl")

    def test_blank_lines_are_skipped_and_unknown_labels_are_not_counted_per_severity(self, tmp_path):
        path = tmp_path / "triage.jsonl"
        path.write_text("\n" + json.dumps({"id": "T-1", "title": "Payment gateway total outage",
                                           "severity": "SEV0"}) + "\n\n", encoding="utf-8")

        result = evaluate_ai4_triage(path)

        assert result["total_cases"] == 1
        assert result["exact_matches"] == 0
        assert all(stats["total"] == 0 and stats["accuracy"] == 0.0 for stats in result["per_severity"].values())


def test_run_all_evaluations_combines_the_three_features():
    result = asyncio.run(ai_evaluation.run_all_evaluations(use_mock=True))

    assert result["evaluated_at"].endswith("+00:00")
    assert (result["ai2"]["provider"], result["ai3"]["provider"]) == ("mock", "mock")
    assert result["ai3"]["drafts"][0]["kind"] == "SUMMARY"
    assert result["ai4"]["total_cases"] == 25


class TestCommandLine:
    def run(self, monkeypatch, capsys, *argv):
        monkeypatch.setattr(sys, "argv", ["ai_evaluation.py", "--commit", "abc1234", *argv])
        ai_evaluation.main()
        return capsys.readouterr().out

    def test_ai3_as_json(self, monkeypatch, capsys):
        out = json.loads(self.run(monkeypatch, capsys, "--eval", "ai3", "--use-mock", "--json", "--timeout", "5"))

        assert list(out) == ["ai3"]
        assert out["ai3"]["checklist_passed_count"] == 3

    def test_ai4_as_markdown(self, monkeypatch, capsys):
        out = self.run(monkeypatch, capsys, "--eval", "ai4", "--markdown")

        assert "### AI-4: Triage Severity Classification" in out
        assert "commit `abc1234`" in out
        assert "### AI-2" not in out

    def test_ai3_as_text_prints_only_its_own_lines(self, monkeypatch, capsys):
        out = self.run(monkeypatch, capsys, "--eval", "ai3", "--use-mock")

        assert "[AI-3 scripted DraftingAdversarialProvider] Checklist Pass: 3/3" in out
        assert "[AI-2" not in out and "[AI-4" not in out

    def test_all_saves_json_and_markdown_and_prints_every_feature(self, tmp_path, monkeypatch, capsys):
        json_out, md_out = tmp_path / "results.json", tmp_path / "report.md"

        out = self.run(monkeypatch, capsys, "--use-mock", "--save-json", str(json_out), "--save-markdown", str(md_out))

        saved = json.loads(json_out.read_text(encoding="utf-8"))
        assert set(saved) == {"evaluated_at", "ai2", "ai3", "ai4"}
        report = md_out.read_bytes()
        assert not report.startswith(b"\xef\xbb\xbf") and b"\r\n" not in report
        assert "### AI-3: Drafting Verification Checklist" in report.decode("utf-8")
        for feature in ("[AI-2", "[AI-3", "[AI-4 Triage]"):
            assert feature in out

    def test_running_the_file_starts_the_command_line(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["ai_evaluation.py", "--help"])

        with pytest.raises(SystemExit) as stopped:
            runpy.run_path(ai_evaluation.__file__, run_name="__main__")

        assert stopped.value.code == 0
        assert "AI Features Evaluation Runner" in capsys.readouterr().out


def test_find_invented_ids_keeps_the_incident_number_it_was_given():
    req = DraftRequest(kind="SUMMARY", incident={"id": 42, "number": 42, "reference": "INC-42", "title": "Timeout"})

    assert _find_invented_ids("See incident #42, then incident #7.", req) == ["incident #7"]
