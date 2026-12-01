// The redesign preview's markup for this part of the landing, styled and animated by the kit in
// public/landing (see LandingPage). Classes and data attributes are the kit's; keep them as they are.
export function IntegrationsSection() {
  return (
    <section className="section" id="tools" aria-labelledby="tools-h">
      <div className="wrap">
        <div className="section-head">
          <h2 id="tools-h">
            Works with Grafana, Prometheus and OpenTelemetry
          </h2>
          <p>
            Alerts arrive on Settle's alert webhooks, one token per tool; repeated events count once, and related alerts join the open incident by correlation key. Your pipeline posts deploys to their own webhook. Logs and metrics stay in your Grafana, where OpenTelemetry sends them, and Settle reads them for the incident.
          </p>
        </div>
        <div className="panel">
          <div className="dg" data-diagram="">
            <script type="application/json" dangerouslySetInnerHTML={{ __html: "{\"layout\": \"fanin\", \"alt\": \"Three ways into Settle: Grafana alert rules and your own tools post alerts to its alert webhooks, your pipeline posts deploys to the deploy webhook, and Settle reads logs and metrics from your Grafana, where OpenTelemetry sends them. Its own uptime checks and heartbeats run inside Settle. Together they make one incident.\", \"sources\": [{\"label\": \"Grafana\", \"icon\": \"grafana\", \"sub\": \"Alert rules\"}, {\"label\": \"Your tools\", \"icon\": \"ui:webhook\", \"sub\": \"Alert webhook\"}, {\"label\": \"GitHub Actions\", \"icon\": \"github-actions\", \"sub\": \"Deploy webhook\"}, {\"label\": \"Prometheus\", \"icon\": \"prometheus\", \"sub\": \"Metrics, via Grafana\"}, {\"label\": \"OpenTelemetry\", \"icon\": \"opentelemetry\", \"sub\": \"Logs, via Grafana\"}, {\"label\": \"Uptime checks\", \"icon\": \"ui:activity\", \"sub\": \"Built in\"}, {\"label\": \"Heartbeats\", \"icon\": \"ui:heart-pulse\", \"sub\": \"Built in\"}], \"target\": {\"label\": \"Settle\", \"icon\": \"ui:siren\"}, \"then\": {\"label\": \"One incident\", \"icon\": \"ui:siren\", \"meta\": \"alerts, deploys, logs\"}}" }} />
          </div>
        </div>
      </div>
    </section>
  )
}
