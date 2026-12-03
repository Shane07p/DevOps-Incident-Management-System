# Incident Management System

IT314 course project, Group 2 (working name **Settle**). A reliability platform for software
teams:
- incident response in the style of incident.io;
- monitoring in the style of Better Stack;

built sprint by sprint.

The documents in [docs/](docs/) are the specification. Start at [docs/README.md](docs/README.md), which lists
every deliverable and document. Every planned feature is in [features.md](docs/2-design/features.md), and the
AI features in the [AI/ML roadmap](docs/2-design/ai-ml-roadmap.md).

## Status

Sprints 1 to 6 are complete, apart from the demo script and demo data (#254). Every work item is
an issue in its sprint's milestone on GitHub; the [implementation plan](docs/3-project-management/implementation-plan.md#work-items)
also lists Sprints 1 to 4 with the PR that finished each item.

| Part | State |
| --- | --- |
| Foundations: Spring Boot 4.1 (package `com.settle`), Flyway (migrations V1–V34), Testcontainers, Swagger, CI, CodeQL, Dependabot, secret scan, hosting with a deploy check | Done |
| Orgs and sign-up, members by email, Google and GitHub sign-in (D48, D50) | Done |
| Login, roles, user administration, disabling members, personal access tokens, your own profile (name and password) | Done |
| Service catalog with SLA targets, dependencies and blast radius, runbooks, on-call schedules, escalation policies | Done |
| Alert intake: tool tokens, the alert webhook, Grafana alerts, deduplication and grouping, the alert inbox; rate limits | Done |
| Monitoring: uptime monitors, heartbeats, Grafana Cloud checks from several regions, each org's own Grafana for logs and metrics | Done |
| Incident response: acknowledge, status and severity changes, reassignment and roles, comments and corrections, evidence links, SLA clocks and breaches, escalation, in-app notifications and optional Resend email through the RabbitMQ outbox, live updates | Done |
| After an incident: postmortems with the closure gate, follow-ups (per incident and across the org), history search, insights, deploy tracking | Done |
| Customers: the public status page, public updates, and the status pages screen | Done |
| AI: similar incidents (pgvector), the AI SRE investigation with Accept and Reject, drafting, triage hints, the MCP server, evaluation runs | Done |
| The redesigned frontend on every page; an accessibility pass | Done |
| Testing: a Cypress end-to-end incident flow, k6 load tests, mutation and property-based tests | Done |
| Demo script and demo data (#254) | In progress |

## Live

| What | URL |
| --- | --- |
| App | https://dev-ops-incident-management-system.vercel.app |
| Backend health | https://incident-backend-f340.onrender.com/actuator/health |
| API docs (Swagger UI) | https://incident-backend-f340.onrender.com/swagger-ui.html |

## Requirements

| Tool | Version | Note |
| --- | --- | --- |
| JDK | 21 or newer | The build targets release 21; a newer JDK compiles against that level |
| Node | 24 | Matches CI |
| Docker | Any recent version | Needed for the database and the Testcontainers tests |

Maven is not required. Use the `mvnw` wrapper in `backend/`.

## Getting started

```bash
cp .env.example .env
docker compose up -d db       # PostgreSQL 16 on localhost:5433

cd backend && ./mvnw spring-boot:run    # http://localhost:8080
cd frontend && npm ci && npm run dev        # http://localhost:5173
```

The frontend dev server proxies `/api` to `http://localhost:8080`, so both run on their own
port without CORS configuration. API docs are at http://localhost:8080/swagger-ui.html.

Four things worth knowing before you change any setting:

- The database is on **5433**, not 5432. A locally installed PostgreSQL service usually owns
  5432 and would shadow the container, which shows up as a confusing password failure.
- `.env` is read by Docker Compose. The backend reads real environment variables, so if you
  change a default, export it too or use the `app` profile below. Leave the defaults alone and
  everything lines up on its own.
- PostgreSQL applies `POSTGRES_PASSWORD` only when it first initialises its data directory. If
  you change the password later, `docker compose down -v` to drop the volume and local data.
- Our tables live in the `incident` schema, not `public`. Look there in any database tool.

### Dev seed data

The seed (the org "Dev org" with `admin@settle.local`, `engineer@settle.local`, and
`viewer@settle.local`, all with password `DevPassw0rd!`, and a `Payments` service) is off by
default (D27), so production and the test suite never load it. Without it, open the app and choose
**Create an org**. Turn it on per command, never by exporting the variable in your shell profile:

```bash
FLYWAY_LOCATIONS=classpath:db/migration,classpath:db/devdata ./mvnw spring-boot:run
```

For `docker compose --profile app`, uncomment `FLYWAY_LOCATIONS` in `.env` instead.

Turning the seed off again is fine: the same database still starts, but the seed's users and
service stay in it. For a database without them, or to try the seed without touching your own,
use a throwaway database instead of resetting your volume:

```bash
docker run --rm -d --name incident-scratch -p 5434:5432 \
  -e POSTGRES_DB=incident -e POSTGRES_USER=incident -e POSTGRES_PASSWORD=incident pgvector/pgvector:0.8.6-pg16-bookworm

# Without the seed
DB_URL=jdbc:postgresql://localhost:5434/incident ./mvnw spring-boot:run
# Or with it
DB_URL=jdbc:postgresql://localhost:5434/incident \
  FLYWAY_LOCATIONS=classpath:db/migration,classpath:db/devdata ./mvnw spring-boot:run

docker stop incident-scratch    # removes the container and its data
```

The local Compose database and Testcontainers use the pinned PostgreSQL 16 Bookworm image
[`pgvector/pgvector:0.8.6-pg16-bookworm`](https://hub.docker.com/r/pgvector/pgvector), which
packages the pgvector extension. Supabase provides pgvector as a managed PostgreSQL extension;
Flyway enables it in the `incident` schema on startup, so the same migration works in local, test,
and hosted databases.

To run the packaged backend and the built UI against the same database instead:

```bash
docker compose --profile app up --build
```

Open http://localhost:8081. nginx serves the UI there and proxies `/api` and `/webhooks` to the
backend, the way the stack runs in Docker (D41).

## Tests

```bash
cd backend    && ./mvnw verify          # JUnit + Testcontainers (Docker must be running), coverage floors
cd backend    && ./mvnw test-compile org.pitest:pitest-maven:mutationCoverage   # mutation testing (also in CI)
cd frontend   && npm test               # Vitest
cd frontend   && npm run cypress:run    # the complete incident flow end to end (#57); needs the stack running
cd ai-service && pytest
cd demo-shop  && pytest
bash scripts/test_demo_warmup.sh        # the demo warm-up script
bash scripts/test_db_backup.sh          # database backup and restore (Docker)
python scripts/check_docs.py            # documentation consistency
```

## Layout

| Path | Contents |
| --- | --- |
| `backend/` | Spring Boot application and Java tests |
| `backend/src/main/resources/db/migration/` | Flyway migrations |
| `backend/src/main/resources/db/devdata/` | Opt-in dev seed data |
| `frontend/` | React screens, components, and frontend tests |
| `frontend/vercel.json` | Vercel routing: `/api` to the Render backend, other paths to the app |
| `docs/` | Design documents, the requirements PDF, diagrams, and sprint notes |
| `.github/workflows/` | CI |
| `compose.yaml` | Local database and packaged application |
| `.env.example` | Example settings, no real credentials |
| `ai-service/` | Python and FastAPI: the AI SRE agent loop (`/investigate`), drafting (`/draft`), triage hints (`/triage`), embeddings through Ollama (`/embed`), and the MCP server (`mcp_server.py`) |
| `scripts/` | The deploy check, the demo warm-up, database backup and restore, and the docs check |
| `perf/` | k6 load tests (NFR-01) |
| `grafana/` | Grafana Cloud alert rules, synthetic checks, and contact points |
| `demo-shop/` | Demo Shop v1: retail simulation with 5 fault switches and OpenTelemetry (Sprint 2) |

`ai-service/` (Python, FastAPI, Ollama) and `demo-shop/` run locally or in optional Compose profiles; see the [AI/ML roadmap](docs/2-design/ai-ml-roadmap.md) and [demo-shop/README.md](demo-shop/README.md).

## Team and plans

The team and their tracks are in [docs/3-project-management/project.md](docs/3-project-management/project.md#team). Each sprint's work is in
[docs/3-project-management/](docs/3-project-management/).

## Deployment

Merging to `main` deploys automatically once CI passes:

| Part | Host | Notes |
| --- | --- | --- |
| Frontend | Vercel | Every pull request also gets a preview link from the Vercel bot |
| Backend | Render (Docker, free tier) | Settings come from environment variables on Render: `DB_URL`, `DB_USERNAME`, `DB_PASSWORD`, `JWT_SECRET` (`openssl rand -base64 32`), `JAVA_TOOL_OPTIONS`. No admin is created at start: the first person signs up and creates an org (D48). `RABBITMQ_URL` (the hosted RabbitMQ). Optional: the `DB_POOL_*`, `RATE_LIMIT_*`, and `OUTBOX_RELAY_DELAY_MS` settings in `.env.example`. `FLYWAY_LOCATIONS` stays unset or `classpath:db/migration`, so the dev seed never loads. Google and GitHub sign-in (D50): `APP_PUBLIC_URL` and each provider's `*_CLIENT_ID` and `*_CLIENT_SECRET`; see [organizations-design.md](docs/2-design/organizations-design.md#part-2-google-and-github-sign-in-d50) |
| Database | Supabase (PostgreSQL) | Reached through the session pooler; tables in the `incident` schema. Back it up with `scripts/db-backup.sh` before a migration or a demo ([demo-day checklist](docs/demo-day-checklist.md#database-backup-and-restore)) |
| Uptime | UptimeRobot | An external uptime bot calls the backend's `/actuator/health` URL every few minutes to keep the free Render service awake; without it, the first request after 15 idle minutes waits for a cold start |
| Deploy check | GitHub Actions (`deploy-check.yml`) | After CI passes on `main`, waits up to 20 minutes for Render to serve the commit's backend (`/actuator/info` names the running commit, from Render's `RENDER_GIT_COMMIT`) and for Vercel's Production deployment, then checks `/actuator/health` and that `/` and `/login` load the app. A failure fails the run, and the run's summary lists each step |
| Messaging | CloudAMQP (RabbitMQ, free plan) | `RABBITMQ_URL` on Render, the instance's AMQP URL. Unset, events wait in the outbox. Set `RESEND_API_KEY`, `MAIL_FROM`, and `MAIL_ALLOWED_ORGS` for email from a verified Resend domain. Use comma-separated org slugs. An empty list skips email for all orgs. `APP_PUBLIC_URL` sets incident links. The health check does not depend on RabbitMQ |

Secrets live only in Render's environment variables, never in the repository.

### Rolling back a bad deploy

1. **Frontend:** in Vercel, open the project's Deployments, pick the last good Production deployment, and choose
   Instant Rollback. It serves again within seconds; the next merge to `main` deploys as usual.
2. **Backend:** in Render, open the service's Events, pick the last good deploy, and choose Rollback. Then revert the
   bad commit on `main` with a pull request, or the next deploy brings it back.
3. **Database:** migrations only go forward. An older backend still starts after a newer migration
   (`spring.flyway.ignore-migration-patterns=*:future`), but if that migration added a `NOT NULL` column without a
   default, the older code's inserts fail. Check the migrations in between before rolling back; to undo a schema
   change, add a new `V` migration. To get the data back, restore the last backup with
   `scripts/db-restore.sh`.
4. Check the result with the Deploy check workflow (Actions, Run workflow), or open `/actuator/health`.

Releases are tagged on `main` as `vMAJOR.MINOR.PATCH` (`git tag -a v1.0.0 -m "…" && git push origin v1.0.0`), so a
known good build has a name to roll back to; `v1.0.0` marks the build shown at the viva.

## Working agreement

Branch from `main`, keep commits attributable to their author, open a focused pull request,
and Shane reviews and merges it. CI must pass before merge. `AGENTS.md` holds the
conventions that apply to both people and coding agents working in this repository.
