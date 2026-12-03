# System design

Settle is a web application for handling production incidents: alerts open incidents, the on-call person is
paged, the team responds and closes them with a postmortem. This is the design of the whole system as built
across all six sprints. The detailed rules are in [architecture.md](architecture.md).

## 1. High-level design

```mermaid
flowchart LR
  subgraph Render[Spring Boot backend on Render]
    Backend[Settle API and workers]
    Mail[EmailWorker]
  end
  Browser[Settle UI: React on Vercel] -->|/api with JWT| Backend
  Tools[Monitoring tools and Grafana alert rules] -->|/webhooks/alerts| Backend
  CI[CI pipelines] -->|/webhooks/deploys| Backend
  Probes[Grafana checks from 2-3 locations] -->|alerts through Grafana alert rules| Backend
  Jobs[Scheduled jobs] -->|heartbeat pings| Backend
  Backend --> Database[(PostgreSQL on Supabase)]
  Backend -->|notification.created outbox events| Queue[RabbitMQ: settle.email]
  Queue -->|deliver notification event| Mail
  Mail -->|send email| Resend[Resend email API]
  Backend -->|queries with a server-side token| Grafana[Grafana Cloud: Prometheus and Loki]
  Backend -. optional .-> AI[ai-service: embedding, triage, investigation, drafting]
  MCP[MCP server, separate optional process] -->|REST API with the caller's token| Backend
  Shop[Demo shop with fault switches] -->|logs and metrics| Grafana
  Shop -->|/webhooks/deploys| Backend
```

## 2. Parts

| Part | What it does | Runs on |
| --- | --- | --- |
| Frontend | React single-page app: every screen, signed in with a JWT | Vercel |
| Backend | Spring Boot API: incidents, alerts, services, on-call, escalation, audit; scheduled workers for escalation, monitors and heartbeats | Render (Docker) |
| Database | PostgreSQL with pgvector; every org's rows are kept apart by `org_id` | Supabase |
| Queue | RabbitMQ, fed by an outbox table; carries notification events to the email worker | CloudAMQP |
| Email | Resend sends each notification by email | Resend |
| Monitoring | Grafana Cloud stores logs and metrics and runs checks and alert rules; alerts come in through a webhook | Grafana Cloud |
| AI service | Python FastAPI: embeddings, triage hint, AI SRE investigation, drafting. Optional: the app works without it | Docker, with Ollama |
| MCP server | Lets AI assistants use Settle through the REST API with a person's own token | Separate process |
| Demo shop | A shop with five fault switches that sends real logs and metrics | Render |

## 3. Deployment

![UML deployment diagram](diagrams/deployment/deployment.svg)

## 4. Technology

| Area | Choice |
| --- | --- |
| Backend | Java 21, Spring Boot 4.1, Spring Data JPA, Spring Security, Flyway |
| Frontend | React, TypeScript, Vite, TanStack Query, Zod, Tailwind |
| Database | PostgreSQL 16 with pgvector |
| AI | Python, FastAPI, Ollama |
| Testing | JUnit, Testcontainers, Vitest, Cypress, pytest, PIT, k6 |
| Delivery | GitHub Actions, Docker |

## 5. Main flows

- **A request:** the browser calls `/api` with its JWT; the backend checks the role and the org, applies the rule,
  and saves the change with a timeline entry and an audit entry in one transaction.
- **An alert:** a tool posts to `/webhooks/alerts` with its token; the backend drops repeats, attaches the alert to
  an open incident with the same correlation key, or opens a new incident and pages the on-call person.
- **A notification:** saved with the change that caused it, it shows in the bell at once; its outbox event goes
  through RabbitMQ to the email worker, which sends it through Resend.

## 6. Design choices

- **The backend decides.** The browser only hides buttons; the server checks every request.
- **One backend, one database.** Escalation deadlines live in the database, so a restart loses nothing.
- **Nothing is lost if the queue is down.** Events wait in the outbox until RabbitMQ is back.
- **AI suggests, people decide.** The AI service never changes an incident, and the app works without it.
