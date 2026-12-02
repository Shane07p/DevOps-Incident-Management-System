-- The label an org's log lines carry their service in, when it differs from the metrics' label: Grafana Cloud
-- labels OTLP logs service_name, whatever the metrics use. Null means the same label as the metrics (D49).
ALTER TABLE telemetry_connection ADD COLUMN log_service_label varchar(100);
