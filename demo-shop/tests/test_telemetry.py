"""Tests for OpenTelemetry metrics, structured logging, and local mode operation."""

import io
from unittest.mock import patch
import pytest

from demo_shop.config import Config
from demo_shop.telemetry import StructuredLogger, TelemetryManager, telemetry, parse_otlp_headers


def test_local_telemetry_mode_no_credentials():
    # In local mode, remote telemetry is disabled and no crash occurs
    assert Config.is_remote_telemetry_enabled() is False
    assert telemetry.in_memory_reader is not None


def test_otlp_parser_skips_invalid_parts_and_accepts_a_raw_authorization_value():
    assert parse_otlp_headers("x-env=test,invalid-part,x-region=local") == {
        "x-env": "test", "x-region": "local",
    }
    assert parse_otlp_headers("opaque-test-authorization") == {
        "Authorization": "opaque-test-authorization",
    }


def test_metric_exporter_failure_keeps_local_metrics_available(monkeypatch, caplog):
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_ENDPOINT", "https://otlp.example.test")
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_HEADERS", "Authorization=Bearer%20test")
    with patch("opentelemetry.exporter.otlp.proto.http.metric_exporter.OTLPMetricExporter",
               side_effect=RuntimeError("stub exporter failure")):
        manager = TelemetryManager()
    try:
        manager.http_requests_total.add(1)
        assert manager.in_memory_reader.get_metrics_data() is not None
        assert "Operating in local mode" in caplog.text
    finally:
        manager.shutdown()


def test_structured_logs_bound_history_and_filter_from_the_requested_time(monkeypatch):
    stale = {"timestamp": "2000-01-01T00:00:00+00:00", "event": "old"}
    monkeypatch.setattr(StructuredLogger, "_buffer", [stale] * 20000)
    StructuredLogger.info(service="demo-shop", event="new")
    entries = StructuredLogger.get_logs()
    assert len(entries) == 10000
    recent = entries[-1]
    assert recent["event"] == "new"
    assert "details" not in recent
    assert StructuredLogger.get_logs(since=recent["timestamp"]) == [recent]


def test_log_redaction_recurses_into_lists(monkeypatch):
    monkeypatch.setattr(StructuredLogger, "_buffer", [])
    StructuredLogger.info(service="demo-shop", event="nested",
                          details={"entries": [{"token": "fake"}, {"count": 2}]})
    assert StructuredLogger.get_logs()[-1]["details"] == {"entries": [{"token": "[REDACTED]"}, {"count": 2}]}


def test_metrics_collection_on_http_requests(client):
    # Perform a few requests
    client.get("/health")
    client.get("/products")

    # Read collected metrics from the OpenTelemetry InMemoryMetricReader
    data = telemetry.in_memory_reader.get_metrics_data()
    assert data is not None

    metric_names = [m.name for rm in data.resource_metrics for sm in rm.scope_metrics for m in sm.metrics]
    assert "demo_http_requests_total" in metric_names
    assert "demo_http_request_duration_seconds" in metric_names


def test_structured_logger_emits_valid_json():
    captured = io.StringIO()
    with patch("sys.stdout", captured):
        StructuredLogger.info(
            service="checkout",
            event="order.created",
            request_id="req-12345",
            details={"order_id": "ord-999", "amount": 150.0},
        )

    output = captured.getvalue().strip()
    assert output.startswith("{") and output.endswith("}")

    import json
    parsed = json.loads(output)
    assert parsed["level"] == "INFO"
    assert parsed["service"] == "checkout"
    assert parsed["event"] == "order.created"
    assert parsed["request_id"] == "req-12345"
    assert parsed["details"]["order_id"] == "ord-999"
    assert "timestamp" in parsed


def test_structured_logger_redacts_sensitive_fields():
    data = {
        "user": "test_user",
        "card_token": "tok_visa_secret_12345",
        "nested": {"password": "SuperSecretPassword123!"},
    }
    sanitized = StructuredLogger._sanitize(data)
    assert sanitized["user"] == "test_user"
    assert sanitized["card_token"] == "[REDACTED]"
    assert sanitized["nested"]["password"] == "[REDACTED]"


def test_otlp_auth_header_parsing_with_base64_padding(monkeypatch):
    from demo_shop.telemetry import TelemetryManager
    # Header containing Base64 padding '='
    base64_auth = "Basic dXNlcjpwYXNz=="
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_ENDPOINT", "http://fake-collector:4318")
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_HEADERS", base64_auth)

    raw_h = Config.OTEL_EXPORTER_OTLP_HEADERS
    headers = parse_otlp_headers(raw_h)
    assert headers.get("Authorization") == "Basic dXNlcjpwYXNz=="


def test_otlp_headers_as_grafana_cloud_generates_them_are_percent_decoded():
    # Grafana Cloud's OpenTelemetry page gives "Authorization=Basic%20<base64>"; sent as is, it is a 401.
    assert parse_otlp_headers("Authorization=Basic%20dXNlcjpwYXNz") == {"Authorization": "Basic dXNlcjpwYXNz"}
    assert parse_otlp_headers("Basic%20dXNlcjpwYXNz==") == {"Authorization": "Basic dXNlcjpwYXNz=="}
    assert parse_otlp_headers(" Authorization=Basic dXNlcjpwYXNz ") == {"Authorization": "Basic dXNlcjpwYXNz"}


def test_metric_export_interval_defaults_to_a_minute_and_reads_the_otel_variable(monkeypatch):
    from demo_shop.config import _metric_export_interval_ms

    monkeypatch.delenv("OTEL_METRIC_EXPORT_INTERVAL", raising=False)
    assert _metric_export_interval_ms() == 60_000
    monkeypatch.setenv("OTEL_METRIC_EXPORT_INTERVAL", "30000")
    assert _metric_export_interval_ms() == 30_000
    monkeypatch.setenv("OTEL_METRIC_EXPORT_INTERVAL", "soon")
    assert _metric_export_interval_ms() == 60_000
    monkeypatch.setenv("OTEL_METRIC_EXPORT_INTERVAL", "10")
    assert _metric_export_interval_ms() == 1_000


def test_remote_export_is_gzipped_and_pushed_at_the_configured_interval(monkeypatch):
    from opentelemetry.exporter.otlp.proto.http import Compression
    from demo_shop import telemetry as telemetry_module

    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_ENDPOINT", "https://otlp.example.test/otlp")
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_HEADERS", "Authorization=Basic%20dXNlcjpwYXNz")
    monkeypatch.setattr(Config, "OTEL_METRIC_EXPORT_INTERVAL_MS", 60_000)
    with patch("opentelemetry.exporter.otlp.proto.http.metric_exporter.OTLPMetricExporter") as exporter,             patch.object(telemetry_module, "PeriodicExportingMetricReader") as reader:
        telemetry_module.TelemetryManager()

    exporter.assert_called_once()
    sent = exporter.call_args.kwargs
    assert sent["endpoint"] == "https://otlp.example.test/otlp/v1/metrics"
    assert sent["headers"] == {"Authorization": "Basic dXNlcjpwYXNz"}
    assert sent["compression"] == Compression.Gzip
    assert reader.call_args.kwargs["export_interval_millis"] == 60_000


def test_metric_labels_use_route_template_not_raw_path(client):
    # Request a product with an ID parameter
    resp = client.get("/products/prod-101")
    assert resp.status_code == 200

    data = telemetry.in_memory_reader.get_metrics_data()
    endpoints = []
    for rm in data.resource_metrics:
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                if m.name == "demo_http_requests_total":
                    for dp in m.data.data_points:
                        endpoints.append(dp.attributes.get("endpoint"))

    # Must contain the route template '/products/{product_id}' and NOT raw '/products/prod-101'
    assert "/products/{product_id}" in endpoints
    assert "/products/prod-101" not in endpoints


def test_checkout_logs_hash_customer_email(client):
    import json
    captured = io.StringIO()
    payload = {
        "customer_email": "sensitive_user@example.com",
        "items": [{"product_id": "prod-101", "quantity": 1, "unit_price": 10.0}],
        "payment_method": "credit_card",
    }
    with patch("sys.stdout", captured):
        resp = client.post("/checkout", json=payload)
        assert resp.status_code == 200

    log_output = captured.getvalue()
    assert "sensitive_user@example.com" not in log_output
    assert "customer_hash" in log_output


def test_metrics_carry_the_service_each_route_belongs_to(client):
    # Settle reads a service's metrics by this label, so it must name the service, not demo-shop.
    client.post("/payments/authorize", json={"order_id": "ord-label-1", "amount": 10.0, "currency": "INR"})
    client.get("/search", params={"q": "shoe"})
    client.get("/health")

    data = telemetry.in_memory_reader.get_metrics_data()
    services = {}
    for rm in data.resource_metrics:
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                if m.name == "demo_http_requests_total":
                    for dp in m.data.data_points:
                        services[dp.attributes.get("endpoint")] = dp.attributes.get("service")

    assert services["/payments/authorize"] == "payments"
    assert services["/search"] == "search"
    assert services["/health"] == "demo-shop"


# ---------------------------------------------------------------------------
# Logs to Grafana: one sender per service, so Loki labels each line with its service_name
# ---------------------------------------------------------------------------

from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter

from demo_shop.telemetry import LogShipper


def _shipper_into(exporter):
    return LogShipper(lambda: exporter)


def test_each_log_line_goes_to_grafana_under_its_own_service():
    exporter = InMemoryLogRecordExporter()
    shipper = _shipper_into(exporter)

    shipper.ship("payments", "ERROR", '{"event":"payment.failed"}', 1_700_000_000_000_000_000)
    shipper.ship("checkout", "INFO", '{"event":"order.created"}', 1_700_000_000_000_000_001)
    shipper.force_flush()

    sent = {r.resource.attributes["service.name"]: r.log_record for r in exporter.get_finished_logs()}
    assert sent["payments"].body == '{"event":"payment.failed"}'
    assert sent["payments"].severity_text == "ERROR"
    assert sent["checkout"].body == '{"event":"order.created"}'
    shipper.ship("payments", "INFO", '{"event":"payment.recovered"}', 1_700_000_000_000_000_002)
    shipper.force_flush()
    assert len(shipper.services()) == 2
    assert exporter.get_finished_logs()[-1].log_record.body == '{"event":"payment.recovered"}'
    shipper.shutdown()


def test_structured_logger_sends_the_json_line_it_prints(monkeypatch):
    exporter = InMemoryLogRecordExporter()
    monkeypatch.setattr(telemetry, "logs", _shipper_into(exporter))
    captured = io.StringIO()
    with patch("sys.stdout", captured):
        StructuredLogger.warning(service="search", event="search.slow", details={"api_token": "abc"})
    telemetry.logs.force_flush()

    (record,) = exporter.get_finished_logs()
    assert record.resource.attributes["service.name"] == "search"
    assert record.log_record.body == captured.getvalue().strip()
    assert "abc" not in record.log_record.body
    telemetry.logs.shutdown()


def test_logs_stay_local_without_an_otlp_endpoint():
    # The default shipper has no exporter: nothing is created, nothing is sent.
    assert Config.is_remote_telemetry_enabled() is False
    telemetry.logs.ship("payments", "INFO", "{}", 1)
    assert telemetry.logs.services() == []


def test_access_log_names_the_service_the_route_belongs_to(client):
    import json

    captured = io.StringIO()
    with patch("sys.stdout", captured):
        client.get("/search", params={"q": "shoe"})

    access = [json.loads(line) for line in captured.getvalue().splitlines() if '"http.access"' in line]
    assert access and access[-1]["service"] == "search"


def test_logs_use_the_metrics_endpoint_and_token(monkeypatch):
    from opentelemetry.exporter.otlp.proto.http import _log_exporter

    built = {}
    monkeypatch.setattr(_log_exporter, "OTLPLogExporter", lambda **kwargs: built.update(kwargs) or "exporter")
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_ENDPOINT", "https://otlp.example/otlp/")
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_HEADERS", "Authorization=Basic%20c3ludGhldGlj")

    assert telemetry._log_exporter_factory()() == "exporter"
    assert built["endpoint"] == "https://otlp.example/otlp/v1/logs"
    assert built["headers"] == {"Authorization": "Basic c3ludGhldGlj"}


def test_logs_refuse_plain_http_outside_development(monkeypatch):
    monkeypatch.setattr(Config, "OTEL_EXPORTER_OTLP_ENDPOINT", "http://otlp.example")
    monkeypatch.setattr(Config, "ENVIRONMENT", "production")

    assert telemetry._log_exporter_factory() is None


def test_request_duration_buckets_are_in_seconds(client):
    # The histogram is in seconds; OpenTelemetry's default edges (0, 5, 10, ... 10000) assume milliseconds and put
    # every request in the first bucket, so p50 and p95 read 2.5 s and 4.75 s whatever the real latency.
    client.get("/search", params={"q": "shoe"})

    data = telemetry.in_memory_reader.get_metrics_data()
    points = [
        dp
        for rm in data.resource_metrics
        for sm in rm.scope_metrics
        for m in sm.metrics
        if m.name == "demo_http_request_duration_seconds"
        for dp in m.data.data_points
        if dp.attributes.get("service") == "search"
    ]
    assert points
    bounds = list(points[0].explicit_bounds)
    assert bounds[0] <= 0.005 and 1.0 in bounds and bounds[-1] <= 10.0
    # A fast local request lands in a bucket at or under 100 ms, not in the first catch-all.
    under_100ms = sum(count for edge, count in zip(bounds, points[0].bucket_counts) if edge <= 0.1)
    assert under_100ms >= 1


def test_search_logs_count_the_query_but_never_send_its_text(client):
    # People type anything into search, an email address included; the logs leave the shop for Grafana.
    import json

    captured = io.StringIO()
    with patch("sys.stdout", captured):
        client.get("/search", params={"q": "someone@example.com"})

    assert "someone@example.com" not in captured.getvalue()
    (line,) = [json.loads(l) for l in captured.getvalue().splitlines() if '"search.executed"' in l]
    assert line["details"]["query_length"] == len("someone@example.com")


def test_a_log_exporter_that_cannot_be_built_leaves_the_shop_logging_locally(caplog):
    def broken():
        raise RuntimeError("exporter setup failed")

    shipper = LogShipper(broken)
    shipper.ship("payments", "INFO", "{}", 1)
    shipper.ship("payments", "INFO", "{}", 2)

    assert shipper.services() == []
    assert sum("Logs stay local" in r.getMessage() for r in caplog.records) == 1
