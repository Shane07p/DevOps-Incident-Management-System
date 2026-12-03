# Deployment

Where each part of Settle runs in production, how the parts talk to each other, and how a change
reaches users. The high-level design is in [architecture.md](architecture.md#1-high-level-design-how-the-parts-fit-together).

![UML deployment diagram of Settle in production](diagrams/deployment/deployment.svg)

The diagram's source is [diagrams/deployment/deployment.puml](diagrams/deployment/deployment.puml) (PlantUML). After changing it,
run `java -jar plantuml.jar -tsvg docs/2-design/diagrams/deployment/deployment.puml` and then repeat with `-tpng`. Each node's environment variables and the deploy pipeline are
in the sections below rather than in the picture, so it stays readable.

## Nodes

| Node | Execution environment | Artifact | Settings (environment variable names; values live only on the host) |
| --- | --- | --- | --- |
| User's device | Web browser | Settle UI, a React 19 single-page app | None |
| Vercel | Edge network | `frontend/dist` (Vite build); `frontend/vercel.json` rewrites `/api/*` to the backend and every other path to `index.html` | None |
| Render, main workspace | Docker container, JVM 21 | The Spring Boot 4.1 jar, copied to `/app/app.jar` by `backend/Dockerfile` and run with `java -jar` | `DB_URL`, `DB_USERNAME`, `DB_PASSWORD`, `JWT_SECRET`, `RABBITMQ_URL`, `RESEND_API_KEY`, `MAIL_FROM`, `MAIL_ALLOWED_ORGS`, `AI_SERVICE_URL`, `AI_SERVICE_TOKEN`, `AI_DEMO_ORG_ID`, `TELEMETRY_SECRET_KEY`, `APP_PUBLIC_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `JAVA_TOOL_OPTIONS`. Render sets `PORT` and `RENDER_GIT_COMMIT`. |
| Supabase | Managed PostgreSQL with pgvector | Tables in the `incident` schema, created by Flyway migrations at backend start | Reached through the session pooler |
| CloudAMQP | Hosted RabbitMQ (free plan) | Exchange `settle.events` and queue `settle.email`, plus `settle.email.failed` for messages that failed three times; the backend declares them when it connects. The backend publishes notification events and its email worker consumes them (D47) | The AMQP URL is `RABBITMQ_URL` on Render |
| Resend | Transactional email API | Sends each notification's email from a verified subdomain of our own domain (SPF, DKIM and DMARC records) | `RESEND_API_KEY` and `MAIL_FROM` on Render; with the key blank, email is off and the bell still works. Only orgs listed in `MAIL_ALLOWED_ORGS` get email |
| Grafana Cloud | Managed Prometheus, Loki, synthetic monitoring and alerting | Synthetic checks from Singapore and Mumbai, alert rules and contact points from `grafana/` | Each org connects its own stack in Settle's Integrations page; the token is stored encrypted (D49) |
| Render, demo workspace | Docker container | `demo_shop` (FastAPI with OpenTelemetry), built by `demo-shop/Dockerfile` | `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` (or the older `GRAFANA_OTLP_ENDPOINT`, `GRAFANA_OTLP_TOKEN`), which carry metrics and logs to Grafana Cloud; `ENVIRONMENT`, `DEMO_SHOP_CONTROL_TOKEN`, `BACKEND_URL`, `TOOL_TOKEN` |
| Render, optional demo AI service (D37) | Docker container, Python 3.12 | `ai-service/Dockerfile` runs Uvicorn on port 8000. Groq serves chat for investigations and drafts from the demo org. | `PORT=8000`, `LLM_PROVIDER=groq`, `LLM_API_KEY`, optional `LLM_MODEL` and `GROQ_BASE_URL`, `AI_SERVICE_TOKEN`, `AI_DEMO_ORG_ID` |
| AI host | Docker Compose, profile `ai` | `ai-service` container running `uvicorn main:app` on port 8000 (`/embed`, `/triage`, `/investigate`, `/draft`) and an `ollama` container with the language and embedding models. The MCP server (`mcp_server.py`) is a separate, optional process that is not part of Compose; its default port 8001 is the demo shop's local port, so set `MCP_PORT` when both run | `OLLAMA_URL`, `OLLAMA_EMBED_MODEL`, `AGENT_MODEL`, `SETTLE_API_URL`, `MCP_PORT` |
| UptimeRobot | Hosted uptime checks, configured in its own account outside this repository | The documented uptime monitor checks the backend's health endpoint to help keep the free service awake | None |
| Google and GitHub | OAuth 2.0 identity providers | Settle's OAuth apps | Client IDs and secrets above |
| GitHub | Repository and GitHub Actions | `ci.yml` (build and test), `deploy-check.yml` (checks each deploy of `main`) | Repository secrets only for CI |

The demo shop has its own Render workspace because Render's 750 free hours are per workspace, and
the backend and the shop each stay awake almost all month.

## Communication paths

| From | To | Protocol and port | What travels |
| --- | --- | --- | --- |
| Browser | Vercel | HTTPS 443 | The app's static files |
| Browser | Vercel, then backend | HTTPS 443, `/api/*` rewritten | JSON requests with the JWT; live updates as server-sent events on `/api/events` |
| Backend | Supabase | JDBC over TLS, session pooler 5432 | Every read and write, through HikariCP; Flyway migrates the schema at start |
| Backend | CloudAMQP | AMQPS 5671 | Outbox events, published with confirms and mandatory routing: an event is marked sent only once a queue takes it (D24) |
| Backend | Resend | HTTPS POST `/emails` | Email for eligible notifications, from the worker with the configured sending address |
| Backend | Monitored targets | HTTP(S) GET | Uptime checks; the connection only reaches addresses the target guard allows |
| Backend | Grafana Cloud | HTTPS, Prometheus and Loki query APIs | Logs and metrics for the incident page and the telemetry screens |
| Grafana Cloud alerting | Backend | HTTPS POST `/webhooks/alerts` (repo contact points) or `/webhooks/grafana` (native Grafana payloads) | Alerts that open or join an incident |
| Grafana synthetic checks | Demo shop | HTTPS GET `/health` | Checks from two regions (D35, D36) |
| Demo shop | Grafana Cloud | OTLP over HTTPS | Metrics once a minute (gzipped) and logs |
| Demo shop | Backend | HTTPS POST `/webhooks/deploys` with a tool token | A deploy event when the bad-deploy fault is switched on |
| Backend | AI host | POST to `AI_SERVICE_URL` over HTTPS in production | Embeddings, triage hints, investigations and drafts, each with its own timeout. A configured shared bearer token authenticates the backend. In hosted demo mode the backend checks the org and sends its ID on investigations and drafts. |
| ai-service | Ollama | HTTP 11434, `/api/chat` and `/api/embed` | Default chat provider and all embeddings |
| ai-service | Groq | HTTPS POST to the chat completions endpoint | Optional demo-org chat inference with the AI service's own API key |
| MCP server | Backend | HTTPS REST with a personal access token | Tool calls from an AI client (FR-28) |
| Backend | Google, GitHub | HTTPS, OAuth 2.0 authorization code flow | Sign-in (D50) |
| UptimeRobot | Backend | HTTPS GET `/actuator/health` | A check every few minutes, which also keeps the free Render service awake |

## From a merge to production

1. A pull request runs `ci.yml`: backend build, tests, coverage floors and PIT; frontend lint, build
   and tests with coverage floors; ai-service and demo-shop tests; Cypress end to end against the
   Compose stack; demo warm-up and database backup checks; the secret scan and the repository rules.
2. A merge to `main` that passes CI deploys itself: Render builds the backend image and Vercel builds
   the frontend.
3. `deploy-check.yml` waits until Render serves a commit whose `backend/` folder matches the merged
   commit's (`/actuator/info` names the commit; Render redeploys only when backend files change) and
   until Vercel's production deployment for the merged commit is ready, then checks `/actuator/health`,
   `/` and `/login`. A failure fails the run.
4. Rolling back is in the [README](../../README.md#rolling-back-a-bad-deploy).

## When a part is down

| Part | What still works |
| --- | --- |
| AI host (or `AI_SERVICE_URL` unset) | Everything else. Similar incidents comes back empty; the AI investigation, drafts and the triage hint answer 503, and the AI panel and the public-update form show that the AI is unavailable while the rest of the page works |
| RabbitMQ (or `RABBITMQ_URL` unset) | Everything but email. Notification events wait in the outbox (PENDING) and their emails go out once the broker is back. The bell never depends on it, nor does the health check |
| Resend (or `RESEND_API_KEY` blank) | Everything but email. A failing send is tried three times, then recorded as FAILED and moved to `settle.email.failed`; a blank key or an org outside `MAIL_ALLOWED_ORGS` yields SKIPPED |
| Grafana Cloud | Everything except the logs and metrics views, which say the data is unavailable |
| Render asleep after 15 idle minutes | The first request waits for a cold start; UptimeRobot's checks prevent this |

## Hosted chat for the demo org (D37)

1. Create a Docker Web Service on Render with root directory `ai-service`. Set `PORT=8000` to match the container's listening port and set the health check path to `/health`. [Render port binding](https://render.com/docs/web-services#port-binding)
2. On the AI service, set `LLM_PROVIDER=groq`, `LLM_API_KEY`, a long random `AI_SERVICE_TOKEN` without spaces, and `AI_DEMO_ORG_ID` to the positive numeric ID of the designated demo org. The signed-in demo user's `GET /api/auth/me` response contains `org.id`. Leave `OLLAMA_URL` unset for a Groq-only deployment. Groq defaults to `openai/gpt-oss-120b`. Use `LLM_MODEL` to override the model or `GROQ_BASE_URL` to override the full chat completions URL. [Supported Groq models](https://console.groq.com/docs/models)
3. On the backend, set `AI_SERVICE_URL` to the new service's HTTPS URL. Set the same `AI_SERVICE_TOKEN` and `AI_DEMO_ORG_ID` on both services. Keep the Groq API key on the AI service.
4. Check that `/health` and `/ready` return 200, then try Investigate and Draft in the demo org. `/ready` reports the Ollama embedding check separately from Groq chat readiness. Similar-incident search on the Groq-only deployment returns no matches because embeddings require Ollama.

When a shared token is configured, the two health endpoints stay public and all other AI service routes require the token. The backend sends chat requests only for the configured demo org. The AI service checks the authenticated request's org ID before using Groq. Ollama remains the default when `LLM_PROVIDER` is unset.

## Local deployment

`compose.yaml` runs the same parts on one machine. The database (PostgreSQL 16 with pgvector, on
port 5433) always starts; the rest are profiles: `app` (backend on 8080 and the nginx-served
frontend on 8081), `ai` (ai-service on 8000 and Ollama on 11434), `queue` (RabbitMQ on 5672, its
management UI on 15672), and `demo` (the demo shop on 8001). The AI, queue and demo-shop ports bind
to 127.0.0.1 only. See the [README](../../README.md) to run it.
