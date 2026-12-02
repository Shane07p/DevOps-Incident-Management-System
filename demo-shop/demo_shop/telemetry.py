"""
OpenTelemetry and structured logging configuration for Demo Shop v1.

Provides real OpenTelemetry metric instruments and JSON-formatted structured logging.
Operates in local mode without credentials or network dependencies, and connects
to Grafana Cloud / OTLP when valid endpoints are supplied (D34, #75): metrics, and the
structured log lines, which Grafana Cloud stores in Loki.
"""

from __future__ import annotations

import datetime
import json
import logging
import sys
import threading
from typing import Any, Callable, Dict, Optional
from urllib.parse import unquote

from opentelemetry import metrics
from opentelemetry._logs import SeverityNumber
from opentelemetry.metrics import CallbackOptions, Observation
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor, LogRecordExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    InMemoryMetricReader,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource

from demo_shop.config import Config

def parse_otlp_headers(raw_h: str) -> dict:
    """Parse OTLP headers from a raw string.

    Supports three formats:
    1. "Basic <base64>" or "Bearer <token>" – returned as Authorization header.
    2. "k1=v1,k2=v2" – split into key/value pairs.
    3. Any other string – treated as raw Authorization header.

    Keys and values are percent-decoded, as the OTel spec says for OTEL_EXPORTER_OTLP_HEADERS, so the
    value Grafana Cloud generates ("Authorization=Basic%20<base64>") works as pasted.
    """
    headers: dict = {}
    raw_h = raw_h.strip()
    if unquote(raw_h).lower().startswith(("basic ", "bearer ")):
        headers["Authorization"] = unquote(raw_h)
    elif "=" in raw_h:
        for part in raw_h.split(","):
            if "=" in part:
                k, v = part.split("=", 1)
                headers[unquote(k.strip())] = unquote(v.strip())
    else:
        headers["Authorization"] = raw_h
    return headers

logger = logging.getLogger("demo_shop")

# Bucket edges for request duration, in seconds. OpenTelemetry's defaults (0, 5, 10, ... 10000) assume
# milliseconds, which put every request in the first bucket and made p50 and p95 read 2.5 s and 4.75 s.
DURATION_BUCKETS_SECONDS = (0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0)


def otlp_target() -> tuple[str, dict]:
    """The OTLP endpoint and headers from the environment; plain HTTP is refused outside local development."""
    endpoint = Config.OTEL_EXPORTER_OTLP_ENDPOINT.rstrip("/")
    if endpoint.lower().startswith("http://") and Config.ENVIRONMENT.lower() != "development":
        raise ValueError("OTLP endpoint must use HTTPS outside local development")
    headers = parse_otlp_headers(Config.OTEL_EXPORTER_OTLP_HEADERS) if Config.OTEL_EXPORTER_OTLP_HEADERS else {}
    return endpoint, headers


_SEVERITY = {"INFO": SeverityNumber.INFO, "WARN": SeverityNumber.WARN, "ERROR": SeverityNumber.ERROR}


class LogShipper:
    """Sends structured log lines to Grafana Cloud over OTLP, with one sender per service the shop plays.

    Grafana Cloud keeps OTLP logs in Loki and labels each line with its sender's service.name as
    `service_name`, so a line from payments is found with {service_name="payments"}. Lines leave in
    background batches; when Grafana is slow or down they are dropped, and the shop carries on.
    Without an exporter (no OTLP endpoint) nothing is created and nothing is sent.
    """

    def __init__(self, exporter_factory: Optional[Callable[[], LogRecordExporter]]):
        self._exporter_factory = exporter_factory
        self._providers: Dict[str, LoggerProvider] = {}
        self._lock = threading.Lock()

    def ship(self, service: str, level: str, line: str, timestamp_ns: int) -> None:
        if self._exporter_factory is None:
            return
        provider = self._provider_for(service)
        if provider is None:
            return
        provider.get_logger("demo_shop").emit(
            timestamp=timestamp_ns,
            severity_text=level,
            severity_number=_SEVERITY.get(level, SeverityNumber.INFO),
            body=line,
        )

    def services(self) -> list[str]:
        return sorted(self._providers)

    def force_flush(self) -> None:
        for provider in list(self._providers.values()):
            provider.force_flush()

    def shutdown(self) -> None:
        with self._lock:
            providers, self._providers = list(self._providers.values()), {}
        for provider in providers:
            provider.shutdown()

    def _provider_for(self, service: str) -> Optional[LoggerProvider]:
        with self._lock:
            provider = self._providers.get(service)
            if provider is None and self._exporter_factory is not None:
                try:
                    exporter = self._exporter_factory()
                except Exception as exc:
                    # A request must never fail because logs can't leave; they still go to stdout.
                    logger.warning("Failed to build the OTLP log exporter: %s. Logs stay local.", exc)
                    self._exporter_factory = None
                    return None
                provider = LoggerProvider(
                    resource=Resource.create(
                        {
                            "service.name": service,
                            "service.environment": Config.ENVIRONMENT,
                            "service.version": Config.DEFAULT_VERSION,
                        }
                    ),
                    shutdown_on_exit=False,
                )
                provider.add_log_record_processor(BatchLogRecordProcessor(exporter))
                self._providers[service] = provider
            return provider


class TelemetryManager:
    """Manages OpenTelemetry MeterProvider and metric instruments."""

    def __init__(self):
        self.meter_provider: Optional[MeterProvider] = None
        self.in_memory_reader: Optional[InMemoryMetricReader] = None
        self.meter = None

        # Gauges/dynamic state tracked for observable callbacks
        self._queue_depth_val: int = 0
        self._queue_lag_val: float = 0.0
        self._cert_days_val: int = 90
        self._fault_states: Dict[str, int] = {
            "slow_gateway": 0,
            "error_spike": 0,
            "bad_deploy": 0,
            "queue_backlog": 0,
            "expiring_certificate": 0,
        }

        self._setup_metrics()
        self.logs = LogShipper(self._log_exporter_factory())

    def _log_exporter_factory(self) -> Optional[Callable[[], LogRecordExporter]]:
        """Builds OTLP log exporters for the same endpoint and token as the metrics, or None in local mode."""
        if not Config.is_remote_telemetry_enabled():
            return None
        try:
            from opentelemetry.exporter.otlp.proto.http import Compression
            from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter

            endpoint, headers = otlp_target()
        except Exception as exc:
            logger.warning("Failed to initialize remote OTLP log exporter: %s. Logs stay local.", exc)
            return None
        logger.info("OpenTelemetry remote OTLP log exporter initialized for %s", endpoint)
        return lambda: OTLPLogExporter(
            endpoint=f"{endpoint}/v1/logs", headers=headers, timeout=5.0, compression=Compression.Gzip
        )

    def _setup_metrics(self):
        resource = Resource.create(
            {
                "service.name": Config.SERVICE_NAME,
                "service.environment": Config.ENVIRONMENT,
                "service.version": Config.DEFAULT_VERSION,
            }
        )

        readers = []

        if Config.is_remote_telemetry_enabled():
            try:
                from opentelemetry.exporter.otlp.proto.http import Compression
                from opentelemetry.exporter.otlp.proto.http.metric_exporter import (
                    OTLPMetricExporter,
                )

                endpoint, headers = otlp_target()

                otlp_exporter = OTLPMetricExporter(
                    endpoint=f"{endpoint}/v1/metrics",
                    headers=headers,
                    timeout=5.0,
                    # Metric payloads are repetitive text; gzip keeps the outbound traffic small.
                    compression=Compression.Gzip,
                )

                readers.append(
                    PeriodicExportingMetricReader(
                        otlp_exporter,
                        export_interval_millis=Config.OTEL_METRIC_EXPORT_INTERVAL_MS,
                    )
                )
                logger.info(
                    "OpenTelemetry remote OTLP metric exporter initialized for %s, every %d ms",
                    endpoint,
                    Config.OTEL_METRIC_EXPORT_INTERVAL_MS,
                )
            except Exception as exc:
                logger.warning(
                    "Failed to initialize remote OTLP metric exporter: %s. Operating in local mode.",
                    exc,
                )

        # Always maintain an InMemoryMetricReader for fast local test inspection
        self.in_memory_reader = InMemoryMetricReader()
        readers.append(self.in_memory_reader)

        self.meter_provider = MeterProvider(
            resource=resource,
            metric_readers=readers,
            views=[
                View(
                    instrument_name="demo_http_request_duration_seconds",
                    aggregation=ExplicitBucketHistogramAggregation(boundaries=DURATION_BUCKETS_SECONDS),
                )
            ],
        )
        metrics.set_meter_provider(self.meter_provider)
        self.meter = self.meter_provider.get_meter("demo_shop")

        # Define metric instruments
        self.http_requests_total = self.meter.create_counter(
            name="demo_http_requests_total",
            description="Total HTTP requests processed by demo shop",
            unit="1",
        )

        self.http_request_duration_seconds = self.meter.create_histogram(
            name="demo_http_request_duration_seconds",
            description="HTTP request processing latency in seconds",
            unit="s",
        )

        self.deploy_events_total = self.meter.create_counter(
            name="demo_deploy_events_total",
            description="Total software deployment events emitted",
            unit="1",
        )

        self.ssl_errors_total = self.meter.create_counter(
            name="demo_ssl_errors_total",
            description="Total simulated SSL/TLS certificate errors",
            unit="1",
        )

        # Observable gauges for real-time state reporting
        self.meter.create_observable_gauge(
            name="demo_queue_depth",
            callbacks=[self._observe_queue_depth],
            description="Current depth of order processing queue",
            unit="1",
        )

        self.meter.create_observable_gauge(
            name="demo_queue_lag_seconds",
            callbacks=[self._observe_queue_lag],
            description="Processing lag of oldest order in queue in seconds",
            unit="s",
        )

        self.meter.create_observable_gauge(
            name="demo_certificate_days_until_expiry",
            callbacks=[self._observe_cert_days],
            description="Days remaining before payment gateway TLS certificate expires",
            unit="d",
        )

        self.meter.create_observable_gauge(
            name="demo_fault_active",
            callbacks=[self._observe_fault_active],
            description="Active state of fault switches (1 if enabled, 0 if disabled)",
            unit="1",
        )

    def _observe_queue_depth(self, options: CallbackOptions):
        yield Observation(self._queue_depth_val, {"queue": "order-fulfillment"})

    def _observe_queue_lag(self, options: CallbackOptions):
        yield Observation(self._queue_lag_val, {"queue": "order-fulfillment"})

    def _observe_cert_days(self, options: CallbackOptions):
        yield Observation(self._cert_days_val, {"host": "gateway.payments.internal"})

    def _observe_fault_active(self, options: CallbackOptions):
        for fault_name, active in self._fault_states.items():
            yield Observation(active, {"fault": fault_name})

    def update_queue_metrics(self, depth: int, lag_seconds: float):
        self._queue_depth_val = max(0, depth)
        self._queue_lag_val = max(0.0, lag_seconds)

    def set_cert_days(self, days: int):
        self._cert_days_val = days

    def set_fault_active(self, fault_name: str, active: bool):
        self._fault_states[fault_name] = 1 if active else 0

    def shutdown(self):
        if self.meter_provider:
            self.meter_provider.shutdown()
        self.logs.shutdown()


# Global telemetry singleton
telemetry = TelemetryManager()


# ---------------------------------------------------------------------------
# Structured Logging
# ---------------------------------------------------------------------------

class StructuredLogger:
    """Emits machine-readable JSON structured logs to stdout, and to Grafana when OTLP is configured."""

    _buffer: list[dict[str, Any]] = []

    @staticmethod
    def _sanitize(data: Any) -> Any:
        if isinstance(data, dict):
            sanitized = {}
            for k, v in data.items():
                if any(secret in k.lower() for secret in ("token", "password", "secret", "card_number")):
                    sanitized[k] = "[REDACTED]"
                else:
                    sanitized[k] = StructuredLogger._sanitize(v)
            return sanitized
        if isinstance(data, list):
            return [StructuredLogger._sanitize(item) for item in data]
        return data

    @classmethod
    def emit(
        cls,
        level: str,
        service: str,
        event: str,
        request_id: Optional[str] = None,
        fault_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        now = datetime.datetime.now(datetime.timezone.utc)
        record = {
            "timestamp": now.isoformat(),
            "level": level.upper(),
            "service": service,
            "event": event,
            "environment": Config.ENVIRONMENT,
        }
        if request_id:
            record["request_id"] = request_id
        if fault_id:
            record["fault_id"] = fault_id
        if details:
            record["details"] = cls._sanitize(details)

        cls._buffer.append(record)
        if len(cls._buffer) > 20000:
            cls._buffer = cls._buffer[-10000:]

        json_line = json.dumps(record, separators=(",", ":"))
        sys.stdout.write(json_line + "\n")
        sys.stdout.flush()
        telemetry.logs.ship(service, record["level"], json_line, int(now.timestamp() * 1_000_000_000))

    @classmethod
    def get_logs(cls, since: Optional[str] = None) -> List[Dict[str, Any]]:
        if not since:
            return list(cls._buffer)
        return [r for r in cls._buffer if r.get("timestamp", "") >= since]

    @classmethod
    def clear_logs(cls):
        cls._buffer.clear()

    @classmethod
    def info(cls, service: str, event: str, **kwargs):
        cls.emit("INFO", service, event, **kwargs)

    @classmethod
    def warning(cls, service: str, event: str, **kwargs):
        cls.emit("WARN", service, event, **kwargs)

    @classmethod
    def error(cls, service: str, event: str, **kwargs):
        cls.emit("ERROR", service, event, **kwargs)
