"""The scenario recorder (#142): the metrics it derives from recorded logs, the files it saves, and how it
finds or launches the demo shop and drives one recording.

The demo shop is a stand-in at the HTTP boundary (httpx.MockTransport); the clock, sleeps and the uvicorn
subprocess are replaced, so nothing here waits, launches a server or touches the network.
"""

from __future__ import annotations

import json
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

import record_scenario

SCENARIOS_DIR = Path(record_scenario.__file__).resolve().parent / "data" / "fixtures" / "scenarios"


def recorded(scenario_id: str):
    """The recorded logs, metrics and fault start of one scenario."""
    scen_dir = SCENARIOS_DIR / scenario_id
    logs = [json.loads(line) for line in (scen_dir / "logs.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    metrics = json.loads((scen_dir / "metrics.json").read_text(encoding="utf-8"))
    metadata = json.loads((scen_dir / "metadata.json").read_text(encoding="utf-8"))
    return logs, metrics, metadata["fault_started_at"]


class HttpxWith:
    """The httpx module with some names replaced, for the recorder only."""

    def __init__(self, **overrides):
        self.__dict__.update(overrides)

    def __getattr__(self, name):
        return getattr(httpx, name)


def stand_in_shop(seen: list, logs: list, deploy_event) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/faults/deploy-event":
            # The real shop answers JSON null when no deploy has happened.
            return httpx.Response(200, content=json.dumps(deploy_event).encode(),
                                  headers={"Content-Type": "application/json"})
        if request.url.path == "/telemetry/logs":
            return httpx.Response(200, json=logs)
        return httpx.Response(200, json={"status": "ok"})

    return httpx.MockTransport(handle)


# ---------------------------------------------------------------------------
# Scenario definitions
# ---------------------------------------------------------------------------

def test_load_scenario_finds_one_past_the_first():
    scenario = record_scenario.load_scenario("SCN-04")

    assert scenario["switch"] == "queue_backlog"
    assert scenario["service"] == "order-fulfillment"


def test_an_unknown_scenario_stops_with_the_valid_ids():
    with pytest.raises(SystemExit) as stopped:
        record_scenario.load_scenario("SCN-99")

    assert "Unknown scenario 'SCN-99'" in str(stopped.value)
    assert "SCN-01" in str(stopped.value) and "SCN-05" in str(stopped.value)


# ---------------------------------------------------------------------------
# compute_metrics against the recordings
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("scenario_id", ["SCN-02", "SCN-03", "SCN-04", "SCN-05"])
def test_metrics_derived_from_a_recording_match_the_saved_metrics(scenario_id):
    logs, saved_metrics, fault_started_at = recorded(scenario_id)

    assert record_scenario.compute_metrics(scenario_id, logs, fault_started_at) == saved_metrics


def test_scn01_latency_is_read_from_access_logs_and_payment_latencies():
    logs, _, fault_started_at = recorded("SCN-01")

    metrics = record_scenario.compute_metrics("SCN-01", logs, fault_started_at)

    baseline = metrics["baseline"]["demo_http_request_duration_seconds"]
    fault = metrics["fault"]["demo_http_request_duration_seconds"]
    assert baseline["unit"] == fault["unit"] == "ms"
    # The slow gateway adds two seconds to payment authorisation; the healthy baseline stays fast.
    assert baseline["p99"] < 100
    assert fault["p50"] >= 2000
    assert fault["p99"] >= fault["p50"]


def test_scn01_without_payment_latencies_uses_the_floor_value():
    metrics = record_scenario.compute_metrics("SCN-01", [], "2026-11-08T00:00:00+00:00")

    assert metrics["baseline"]["demo_http_request_duration_seconds"]["p99"] == 5.0
    assert metrics["fault"]["demo_http_request_duration_seconds"]["p50"] == 5.0


def test_scn02_without_access_logs_counts_checkout_outcome_events():
    logs, _, fault_started_at = recorded("SCN-02")
    events_only = [log for log in logs if log.get("event") != "http.access"]
    fault_events = [log["event"] for log in events_only if log["timestamp"] >= fault_started_at]
    failed = fault_events.count("checkout.transaction_failed")
    completed = fault_events.count("checkout.completed")

    metrics = record_scenario.compute_metrics("SCN-02", events_only, fault_started_at)

    assert failed > completed > 0
    assert metrics["baseline"]["demo_http_requests_total"] == {"success_rate": 1.0, "error_rate": 0.0}
    assert metrics["fault"]["demo_http_requests_total"] == {
        "success_rate": round(completed / (failed + completed), 2),
        "error_rate": round(failed / (failed + completed), 2),
    }


@pytest.mark.parametrize("scenario_id", ["SCN-02", "SCN-03"])
def test_checkout_scenarios_with_no_checkout_traffic_read_as_healthy(scenario_id):
    metrics = record_scenario.compute_metrics(scenario_id, [], "2026-11-08T00:00:00+00:00")

    healthy = {"demo_http_requests_total": {"success_rate": 1.0, "error_rate": 0.0}}
    assert metrics == {"baseline": healthy, "fault": healthy}


def test_an_unknown_scenario_has_no_metrics():
    logs, _, fault_started_at = recorded("SCN-01")

    assert record_scenario.compute_metrics("SCN-99", logs, fault_started_at) == {"baseline": {}, "fault": {}}


# ---------------------------------------------------------------------------
# save_recording
# ---------------------------------------------------------------------------

def test_save_recording_writes_the_four_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(record_scenario, "FIXTURES_DIR", tmp_path)
    logs, metrics, fault_started_at = recorded("SCN-04")

    out_dir = record_scenario.save_recording(
        scenario_id="SCN-04", switch="queue_backlog", service="order-fulfillment", logs=logs, metrics=metrics,
        deploy_events=[], fault_started_at=fault_started_at, baseline_seconds=5, fault_seconds=8, rate=4.0,
    )

    assert out_dir == tmp_path / "SCN-04"
    saved_logs = [json.loads(line) for line in (out_dir / "logs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert saved_logs == logs
    assert json.loads((out_dir / "metrics.json").read_text(encoding="utf-8")) == metrics
    assert json.loads((out_dir / "deploy_events.json").read_text(encoding="utf-8")) == []
    metadata = json.loads((out_dir / "metadata.json").read_text(encoding="utf-8"))
    assert {k: metadata[k] for k in ("scenario_id", "switch", "service", "fault_started_at", "baseline_seconds",
                                     "fault_seconds", "rate")} == {
        "scenario_id": "SCN-04", "switch": "queue_backlog", "service": "order-fulfillment",
        "fault_started_at": fault_started_at, "baseline_seconds": 5, "fault_seconds": 8, "rate": 4.0,
    }
    assert metadata["recorded_at"].endswith("+00:00")
    assert f"({len(logs)} logs," in capsys.readouterr().out


# ---------------------------------------------------------------------------
# ensure_server_running
# ---------------------------------------------------------------------------

class FakePopen:
    launched: list = []

    def __init__(self, cmd, cwd, stdout, stderr):
        self.cmd, self.cwd = cmd, cwd
        self.terminated = False
        FakePopen.launched.append(self)

    def terminate(self):
        self.terminated = True


@pytest.fixture
def no_real_server(monkeypatch):
    FakePopen.launched = []
    monkeypatch.setattr(record_scenario, "subprocess", SimpleNamespace(Popen=FakePopen, DEVNULL=subprocess.DEVNULL))
    sleeps: list = []
    clock = {"now": 0.0}
    monkeypatch.setattr(record_scenario, "time", SimpleNamespace(time=lambda: clock["now"], sleep=sleeps.append))
    return SimpleNamespace(sleeps=sleeps, clock=clock)


def health_answers(monkeypatch, answers: list):
    """Each health probe takes the next answer: a status code, or an exception to raise."""
    probes = []

    def get(url, timeout):
        probes.append(url)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer)

    monkeypatch.setattr(httpx, "get", get)
    return probes


def test_a_running_shop_is_used_as_it_is(monkeypatch, no_real_server, capsys):
    probes = health_answers(monkeypatch, [200])

    assert record_scenario.ensure_server_running("http://127.0.0.1:8123") is None
    assert probes == ["http://127.0.0.1:8123/health"]
    assert FakePopen.launched == []
    assert "Connected to running demo-shop" in capsys.readouterr().out


def test_a_missing_shop_is_launched_and_waited_for(monkeypatch, no_real_server, capsys):
    refused = httpx.ConnectError("connection refused")
    probes = health_answers(monkeypatch, [refused, refused, 503, 200])

    proc = record_scenario.ensure_server_running("http://127.0.0.1:8123")

    assert proc is FakePopen.launched[0]
    assert proc.cmd == [sys.executable, "-m", "uvicorn", "demo_shop.app:app", "--host", "0.0.0.0", "--port", "8123"]
    assert Path(proc.cwd).name == "demo-shop"
    assert len(probes) == 4
    assert no_real_server.sleeps == [0.5]  # only a refused probe waits before the next one
    assert "Demo-shop server is ready." in capsys.readouterr().out


def test_a_shop_that_never_answers_is_stopped_and_reported(monkeypatch, no_real_server):
    health_answers(monkeypatch, [503])
    times = iter([0.0, 16.0])
    monkeypatch.setattr(record_scenario.time, "time", lambda: next(times))

    with pytest.raises(RuntimeError, match="failed to start on http://shop.test within 15 seconds"):
        record_scenario.ensure_server_running("http://shop.test")

    (proc,) = FakePopen.launched
    assert proc.cmd[-1] == "8001"  # no port in the URL: the shop's default
    assert proc.terminated


# ---------------------------------------------------------------------------
# control and record_live
# ---------------------------------------------------------------------------

def test_a_failing_control_call_names_the_status_and_records_nothing():
    client = httpx.Client(base_url="http://shop.test",
                          transport=httpx.MockTransport(lambda request: httpx.Response(500)))

    with pytest.raises(RuntimeError, match=r"POST /faults/reset failed with HTTP 500; nothing was recorded"):
        record_scenario.control(client, "POST", "/faults/reset")


def test_record_live_opens_and_closes_its_own_client(tmp_path, monkeypatch):
    monkeypatch.setattr(record_scenario, "FIXTURES_DIR", tmp_path)
    monkeypatch.setenv("DEMO_SHOP_CONTROL_TOKEN", "control-secret")
    sleeps: list = []
    monkeypatch.setattr(record_scenario, "time", SimpleNamespace(sleep=sleeps.append))
    logs, _, _ = recorded("SCN-03")
    deploy_event = json.loads((SCENARIOS_DIR / "SCN-03" / "deploy_events.json").read_text(encoding="utf-8"))[0]
    seen: list = []
    opened: list = []

    def client_factory(**kwargs):
        client = httpx.Client(transport=stand_in_shop(seen, logs, deploy_event), **kwargs)
        opened.append(client)
        return client

    monkeypatch.setattr(record_scenario, "httpx", HttpxWith(Client=client_factory))

    out_dir = record_scenario.record_live("SCN-03", rate=4.0, baseline_seconds=3, fault_seconds=4,
                                          base_url="http://shop.test")

    (client,) = opened
    assert client.is_closed
    assert sleeps == [3, 4]
    assert all(request.headers["Authorization"] == "Bearer control-secret" for request in seen)
    start = next(request for request in seen if request.url.path == "/traffic/start")
    assert json.loads(start.content) == {"rate": 4.0, "duration_seconds": 12, "target_url": "http://shop.test"}
    toggles = [json.loads(request.content) for request in seen if request.url.path == "/faults/bad_deploy"]
    assert toggles == [{"enabled": True}, {"enabled": False}]
    assert json.loads((out_dir / "deploy_events.json").read_text(encoding="utf-8")) == [deploy_event]
    assert json.loads((out_dir / "metadata.json").read_text(encoding="utf-8"))["switch"] == "bad_deploy"
    assert len((out_dir / "logs.jsonl").read_text(encoding="utf-8").splitlines()) == len(logs)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

class LaunchedShop:
    def __init__(self, wait_error: Exception | None = None):
        self.wait_error = wait_error
        self.calls: list = []

    def terminate(self):
        self.calls.append("terminate")

    def wait(self, timeout):
        self.calls.append(("wait", timeout))
        if self.wait_error:
            raise self.wait_error

    def kill(self):
        self.calls.append("kill")


@pytest.fixture
def cli(tmp_path, monkeypatch):
    """main() against the stand-in shop, saving under tmp_path."""
    monkeypatch.setattr(record_scenario, "FIXTURES_DIR", tmp_path)
    monkeypatch.delenv("DEMO_SHOP_CONTROL_TOKEN", raising=False)
    monkeypatch.setattr(record_scenario, "time", SimpleNamespace(sleep=lambda seconds: None))
    seen: list = []
    logs, _, _ = recorded("SCN-02")
    monkeypatch.setattr(record_scenario, "httpx", HttpxWith(
        Client=lambda **kwargs: httpx.Client(transport=stand_in_shop(seen, logs, None), **kwargs)))

    def run(argv, server):
        targets = []
        monkeypatch.setattr(record_scenario, "ensure_server_running", lambda url: targets.append(url) or server)
        monkeypatch.setattr(sys, "argv", ["record_scenario.py", *argv])
        record_scenario.main()
        return SimpleNamespace(targets=targets, seen=seen, out=tmp_path)

    return run


def test_main_records_each_scenario_and_stops_the_shop_it_launched(cli):
    shop = LaunchedShop()

    result = cli(["SCN-02", "SCN-05", "--rate", "4", "--baseline", "1", "--fault", "2", "--url", "http://shop.test"],
                 shop)

    assert result.targets == ["http://shop.test"]
    for scenario_id, switch in (("SCN-02", "error_spike"), ("SCN-05", "expiring_certificate")):
        metadata = json.loads((result.out / scenario_id / "metadata.json").read_text(encoding="utf-8"))
        assert (metadata["switch"], metadata["rate"], metadata["baseline_seconds"], metadata["fault_seconds"]) == (
            switch, 4.0, 1, 2)
    assert shop.calls == ["terminate", ("wait", 5)]


def test_main_kills_a_launched_shop_that_does_not_stop(cli):
    shop = LaunchedShop(wait_error=subprocess.TimeoutExpired("uvicorn", 5))

    cli(["SCN-04", "--baseline", "0", "--fault", "0"], shop)

    assert shop.calls == ["terminate", ("wait", 5), "kill"]


def test_main_leaves_a_shop_it_did_not_launch_running(cli):
    result = cli(["SCN-04", "--baseline", "0", "--fault", "0"], None)

    assert result.targets == [record_scenario.BASE_URL]
    assert (result.out / "SCN-04" / "logs.jsonl").exists()


def test_running_the_file_starts_the_command_line(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["record_scenario.py", "--help"])

    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(record_scenario.__file__, run_name="__main__")

    assert stopped.value.code == 0
    assert "Record demo-shop fault scenarios." in capsys.readouterr().out
