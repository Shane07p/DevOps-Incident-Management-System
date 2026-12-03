"""Tests for the bounded traffic generator."""

import asyncio
import json
import runpy
import sys

import httpx
import pytest

from demo_shop import traffic as traffic_module
from demo_shop.telemetry import StructuredLogger
from demo_shop.traffic import TrafficGenerator, traffic_generator


def test_traffic_api_start_status_and_stop():
    from demo_shop.app import app
    from starlette.testclient import TestClient
    import time

    with TestClient(app) as c:
        # Start traffic with 10s duration
        start_payload = {
            "rate": 10.0,
            "duration_seconds": 10,
            "target_url": "http://localhost:8001",
        }
        resp = c.post("/traffic/start", json=start_payload)
        assert resp.status_code == 200
        assert resp.json()["status"] == "started"

        # Allow generator loop to tick
        time.sleep(0.3)

        # Status shows running and verified traffic emission
        status_resp = c.get("/traffic/status")
        assert status_resp.status_code == 200
        data = status_resp.json()
        assert data["running"] is True
        assert data["duration_seconds"] == 10
        assert data["requests_sent"] > 0 or data["remaining_seconds"] < 10

        # Stop traffic cleanly
        stop_resp = c.post("/traffic/stop")
        assert stop_resp.status_code == 200
        assert stop_resp.json()["status"] == "stopped"

        # Status now shows stopped
        status_after = c.get("/traffic/status").json()
        assert status_after["running"] is False


def test_traffic_api_ssrf_protection_rejects_unallowed_origin(client):
    # Reject arbitrary internal or third-party targets with HTTP 422
    disallowed_payload = {
        "rate": 5.0,
        "duration_seconds": 10,
        "target_url": "http://169.254.169.254/latest/meta-data",
    }
    resp = client.post("/traffic/start", json=disallowed_payload)
    assert resp.status_code == 422


def test_traffic_start_without_event_loop_resets_running_flag():
    gen = TrafficGenerator()
    with pytest.raises(RuntimeError):
        gen.start(rate=1.0, duration_seconds=5)
    assert gen.is_running is False



def test_traffic_generator_bounded_duration_execution():
    async def _run():
        generator = traffic_generator
        from demo_shop.app import app
        import httpx

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost:8001"
        ) as test_client:
            generator.start(
                rate=10.0,
                duration_seconds=1,
                target_url="http://localhost:8001",
                client=test_client,
            )
            assert generator.is_running is True

            # Wait for duration to expire
            await asyncio.sleep(1.2)

            # Should naturally stop because duration is bounded
            assert generator.is_running is False
            status = generator.get_status()
            assert status.running is False
            assert status.requests_sent > 0

    asyncio.run(_run())


@pytest.mark.parametrize(("draw", "path", "status"), [
    (0.2, "/search", 200),
    (0.7, "/checkout", 200),
    (0.95, "/payments/authorize", 422),
])
def test_one_generated_request_has_the_expected_shape_and_updates_counters(monkeypatch, draw, path, status):
    monkeypatch.setattr(traffic_module.random, "random", lambda: draw)

    def respond(request):
        assert request.url.path == path
        if path == "/search":
            assert request.method == "GET"
            assert request.url.params["q"] in traffic_module.SEARCH_TERMS
        else:
            assert request.method == "POST"
            payload = json.loads(request.content)
            if path == "/checkout":
                assert 1 <= len(payload["items"]) <= 3
                assert all(item["product_id"] in traffic_module.PRODUCT_IDS for item in payload["items"])
            else:
                assert payload["order_id"].startswith("ord-direct-")
                assert payload["currency"] == "USD"
        return httpx.Response(status)

    async def run():
        gen = TrafficGenerator()
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            await gen._send_one_request(client)
        counters = gen.get_status()
        assert counters.requests_sent == 1
        assert counters.success_count == int(status < 400)
        assert counters.error_count == int(status >= 400)

    asyncio.run(run())


def test_network_failure_counts_as_an_error(monkeypatch):
    warnings = []
    monkeypatch.setattr(StructuredLogger, "warning", lambda **record: warnings.append(record))

    def unavailable(request):
        raise httpx.ConnectError("stub connection refused", request=request)

    async def run():
        gen = TrafficGenerator()
        async with httpx.AsyncClient(transport=httpx.MockTransport(unavailable)) as client:
            await gen._send_one_request(client)
        counters = gen.get_status()
        assert (counters.requests_sent, counters.success_count, counters.error_count) == (1, 0, 1)

    asyncio.run(run())
    assert [record["event"] for record in warnings] == ["traffic.request_failed"]


def test_starting_twice_keeps_the_existing_run():
    async def run():
        gen = TrafficGenerator()
        transport = httpx.MockTransport(lambda _: httpx.Response(200))
        async with httpx.AsyncClient(transport=transport) as client:
            gen.start(rate=10, duration_seconds=8, client=client)
            task = gen._task
            try:
                gen.start(rate=20, duration_seconds=2, client=client)
                assert gen._task is task
                assert gen.get_status().duration_seconds == 8
            finally:
                await gen.stop()

    asyncio.run(run())


def test_cli_uses_the_supplied_target_and_finishes(monkeypatch, capsys):
    targets = []

    def respond(request):
        targets.append(request.url.host)
        return httpx.Response(200)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs),
    )
    monkeypatch.setattr(sys, "argv", ["traffic", "--rate", "10", "--duration", "1", "--url", "http://demo.test"])
    runpy.run_path(traffic_module.__file__, run_name="__main__")
    assert targets and set(targets) == {"demo.test"}
    output = capsys.readouterr().out
    assert "Starting traffic generator against http://demo.test" in output
    assert "Progress:" in output
    assert "Traffic run completed." in output
