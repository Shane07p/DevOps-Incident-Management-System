# Project Structure and Design

## 1. High-level design: how the parts fit together

```mermaid
flowchart TD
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

Settle is multi-tenant: anyone signs up and creates an org, and every org-owned row carries `org_id`,
filtered by Hibernate (D48, [design](organizations-design.md)).

The backend is the authority for status changes, timing, and permissions. Browser validation helps the user, but the backend checks every request again. The AI service investigates evidence sent by the backend and has no database connection. The separate MCP server calls the REST API with the person's token and permissions. The parts arrive sprint by sprint (see [sprint-plan.md](../3-project-management/sprint-plan.md)); the first version was one backend instance, one database, and a scheduled escalation task.

What runs where, and why it stays small (D24, D33, D46):
- **One backend instance, one database.** Escalation polls the database for due deadlines; it does not need a queue.
- **In-app notifications** (the bell) are saved in the same transaction as the change that causes them, so they roll back together.
- **Email** follows the in-app bell (D47, #314). Each notification and its `NOTIFICATION_CREATED` outbox event commit together. The relay publishes on `settle.events` with key `notification.created`, and the durable `settle.email` queue routes it to the email worker. Pending legacy escalation events stay in the database and the relay ignores their old event types.
- **Delivery** looks up the recipient in the notification's org, sends through Resend outside the DB transaction, and records the outcome by message ID. Resend receives the same idempotency key on retries and redeliveries. The worker uses three send attempts with backoff. After the last failure, it records `FAILED` and RabbitMQ moves the rejected message to `settle.email.failed`. If the Resend key is blank, the org is outside `MAIL_ALLOWED_ORGS`, or the recipient is disabled, it acknowledges the message and records `SKIPPED`. With a blank `RABBITMQ_URL`, the outbox waits for a broker and the bell still works.
- **Live updates** come from the backend itself: the backend sends server-sent events after committed timeline writes, and the frontend refreshes the affected incident queries.
- **No Redis** while there is one backend instance: in-memory caches (Caffeine) cover rate limits. Redis is for sharing state between several instances.

The HLD from 2 November is a design snapshot with the backend split into its parts. The chart above and the [deployment diagram](deployment.md) describe the current system. Its Eraser source is [diagrams/architecture/hld.eraser](diagrams/architecture/hld.eraser), so changes to it show up in a diff. When the architecture changes, update the source, then export the image again with its background on: a transparent image loses its lines and labels in GitHub's dark theme.

![HLD v4](diagrams/architecture/hld.png)

## 2. Code layout

Folders are listed in the [README](../../README.md#layout). Inside the backend, each feature (`auth`,
`audit`, `catalog`, `incident`, `alert`, `notification`; `postmortem` arrives in Sprint 5)
has one folder per layer, and shared code lives in `common/`. See the Layout section of
[backend/AGENTS.md](../../backend/AGENTS.md#layout). Controllers receive requests, services apply rules, and repositories read
and write records. Do not return JPA entities directly as API responses, and don't add an interface
for every service class.

## 3. Main screens and API operations

| Screen | Main operations |
| --- | --- |
| Login | Sign in and sign out |
| Services and on-call | View services; Admin edits configuration and on-call slots |
| Incident board | List and filter incidents by status, service, and severity |
| Incident detail | Acknowledge, assign, change status, comment, and read the timeline |
| History and postmortem | Search older incidents; read fixes; edit postmortems and action items |
| Notifications | View and mark personal notifications as read |

Use REST endpoints under `/api`. Examples are `GET/POST /api/incidents`, `GET /api/incidents/search` (with an optional `q` and optional service, severity, status, and page filters), `POST /api/incidents/{id}/acknowledge`, and `POST /api/incidents/{id}/transitions`. Search covers incident titles, descriptions, and timeline text with PostgreSQL full-text indexes, and reports which fields matched when a keyword is supplied. Monitoring tools post alerts to `POST /webhooks/alerts`, outside `/api` and outside JWT login (D32). Define exact fields in OpenAPI as each feature is built. Use separate endpoints for status, assignment, and severity changes so their rules stay clear.

AI-1 adds `GET /api/incidents/{id}/similar` for up to three advisory, same-org matches,
`GET /api/incidents/duplicate-check` for a non-blocking open-incident warning, and
`mode=semantic` on history search while retaining its filters and pagination. The provisional
cosine-similarity threshold is 0.70; when the AI service is disabled, these searches return empty
results rather than errors.

## 4. Low-level design: main records

This is a starting data model, not a complete migration script. Use foreign keys and validate required fields.

| Record | Important fields |
| --- | --- |
| User | ID, name, login, password hash, role |
| Team and membership | Team ID, name; user-to-team membership. Not built: team ownership is open (D19) |
| Service | ID, name, owner (a user), criticality, fallback contact (a user) |
| SLA target | Service, severity, response minutes, resolution minutes |
| On-call slot | Service, responder, start time, end time |
| Escalation policy and steps | One policy per service; each step has a number, a responder, and waiting minutes |
| Incident | ID, service, title, description, severity, status, assignee, creator, timestamps, copied SLA targets, version |
| Alert | Source, event ID, service, correlation key, incident ID, status (`NEW` when it opened its incident, `ATTACHED` when it joined one), received time, payload fingerprint |
| Timeline entry | ID, incident, actor, event type, details, time, optional corrected-entry ID |
| Escalation task | Incident, copied steps, current step, next due time, state |
| Notification | Recipient, incident, message, creation time, read time |
| Postmortem | Incident, summary, known cause or unknown, fix, lessons |
| Action item | Postmortem, description, owner, completion state |
| Audit entry | Actor, configuration change, time |

Store timestamps in UTC. `@Version` on Incident detects competing changes. Use a unique constraint on `(source, event_id)` to prevent duplicate alert delivery. Every service has SLA targets for all four severities; the API refuses a service without them. A fallback contact and an escalation policy are optional: without a fallback contact, an incident outside every shift has no assignee, and without a policy it is not escalated.

## 5. Main classes

| Class | Responsibility |
| --- | --- |
| `IncidentService` | Create, acknowledge, assign, change severity, and change status |
| `TransitionPolicy` | Check allowed status transitions |
| `SlaCalculator` | Calculate elapsed time and whether targets were exceeded |
| `AlertIntakeService` | Authenticate the calling tool's token (D31) |
| `AlertService` | Check duplicates, then link the alert to an active incident or create one (D06, D07) |
| `OnCallService` | Select the responder for a service and time |
| `EscalationService`, `EscalationWorker` | Check persisted deadlines and advance unanswered incidents; the worker runs each step in its own transaction |
| `OutboxRelay` | Publish committed outbox events to RabbitMQ, and mark each one sent once the broker confirms it (D24) |
| `NotificationService` | Create in-app notifications and email outbox events in the same transaction, and read in-app notifications |
| `EmailWorker` | Consume notification events, deduplicate deliveries, and send email through Resend |
| `PostmortemService` | Save postmortems and action items |

`TransitionPolicy` arrives with status changes (#84), and `PostmortemService` with postmortems (Sprint 5). Inject a `Clock` into timing code so tests can control time. Keep the transition and timing rules as ordinary Java methods that can be unit-tested and mutation-tested.

## 6. Create and group incidents

For a manual report, validate the service and required fields, select its current on-call responder or fallback, and create an OPEN incident. Save its SLA targets, initial timeline entry, notification, and escalation task in the same database transaction.

For an incoming alert:

1. Check the calling tool's bearer token (D31) and validate the payload. Reject invalid requests.
2. Check the source and event ID. A retry with the same content returns the existing result; the same ID with changed content is rejected with 409. Which fields count as content is D06.
3. If an explicit correlation key matches an active incident for that source and service, attach the alert to it (D07).
4. Otherwise create an incident using the same creation flow as a manual report.

Active means neither RESOLVED nor CLOSED. A recurrence after resolution creates a new incident. Without a correlation key, different events create separate incidents. Matching service names or similar text is not enough to merge them. Separate incidents can still concern related services; we defer automatic cross-service grouping.

Keep the duplicate check and grouping operation in a transaction. For this small application, alert intake can briefly lock the service row before checking and creating a matching incident. This prevents two simultaneous alerts from creating two incidents for the same key. Keep the event uniqueness constraint as a final safeguard.

## 7. Acknowledgement and escalation

Acknowledgement changes OPEN to ACKNOWLEDGED, makes the accepted acknowledger the assignee, records that person and time, stops the response clock, and cancels pending acknowledgement escalation. Any authorized Engineer or Admin may acknowledge an OPEN incident, even if they are not the current assignee. It does not stop the resolution clock.

A scheduled task checks stored due times. Before escalating, it checks again that the incident is OPEN and unacknowledged. It then notifies the next contact, writes a timeline entry, and stores the next deadline. Escalation does not change the assignee; the escalation task records which contact has been notified. The initial responder receives the first configured waiting period; later steps name the next contacts and their waiting periods. After the final unanswered step, notify the fallback once and mark the escalation task exhausted. The incident remains OPEN and can still be acknowledged.

For example, if A is assigned and escalation notifies B, A stays assigned until an acknowledgement succeeds. If A acknowledges first, A owns the response; if B acknowledges first, ownership moves to B. After acknowledgement, changing the owner requires an explicit reassignment.

Acknowledgement and escalation must both update the incident version. Escalation must explicitly force a version increment even though it only changes notification/task records, so an acknowledgement race can still roll back the losing transaction. Status, severity, and manual assignment changes also use the incident version. Their incident, task, timeline, and notification changes must commit together. If a version conflict occurs, roll back the whole operation and re-read the incident; the scheduled task must never blindly retry an old escalation decision. A stale user command returns a conflict and asks the screen to refresh.

If escalation commits just before acknowledgement, its notification may already exist. Acknowledgement stops later escalation; it cannot retract a notification already seen. After a restart, process an overdue step once, then allow the next responder their full configured waiting period.

Comments and amendments are separate timeline inserts. They do not require an expected Incident version or update the Incident row, including its last-updated field. Persist them through the timeline repository without mutating a parent-owned collection that increments the incident version. Two authorized users can therefore comment at the same time without overwriting or rejecting each other. Give entries their own IDs and sort by recorded time and ID for stable display; this is not a strict commit-order guarantee. Comments remain allowed on CLOSED incidents as follow-up notes and do not reopen them.

## 8. Status and SLA rules

Normal path:

`OPEN → ACKNOWLEDGED → INVESTIGATING → IDENTIFIED → MONITORING → RESOLVED → CLOSED`

Also allow INVESTIGATING → MONITORING when recovery can be checked without a confirmed cause, and MONITORING → INVESTIGATING when the problem continues. Reject other transitions in the first version. Do not invent a root cause to move forward.

Both SLA clocks start at incident creation. The response clock ends at the first accepted acknowledgement; the resolution clock ends at RESOLVED. Compare elapsed continuous time with the copied target. Exceeding the target is a breach; reaching it exactly is not yet a breach.

Targets stay fixed for that incident even if severity or service settings change later. Severity changes affect displayed priority and are recorded with a reason. Adding alerts, assigning another responder, or returning to investigation does not restart either clock. No pauses, business calendars, or reopening are included initially.

RESOLVED requires a recovery note. CLOSED requires a REVIEWED postmortem for SEV1 and SEV2; SEV3 and SEV4 may close without one (D17, #239). An Engineer or Admin other than the person who last edited the postmortem reviews it. Action items may remain open after closure.

## 9. Access and history

Within an org, authenticated users can read shared incident records, including search results; nobody sees another org's. Viewers cannot change them. Engineers and Admins can respond to incidents and edit postmortems. Only Admins change users, service settings, on-call slots, and escalation policies. Personal notifications are visible only to their recipient.

Use stateless JWT bearer tokens with a per-user token version for revocation (D21), and hashed passwords. CSRF protection is not needed because the browser never sends a bearer token on its own. The alert endpoint uses separate source authentication. Keep secrets out of Git and logs.

Status, ownership, severity, and comment events are append-only through the application. Correct an entry by adding an attributed amendment. Configuration changes receive audit entries. This is an application rule, not a claim that a database administrator cannot alter the database.

## 10. Optional AI extension

The planned features and their order are in [docs/2-design/ai-ml-roadmap.md](ai-ml-roadmap.md).

Start with one useful feature: retrieve previous incidents and ask a local model to suggest investigation steps from their fixes. Show the referenced incident IDs and label the result as a suggestion. A similar past incident does not prove the same cause.

Limit the context, validate structured output, and apply a timeout. If the model fails, users can still search history and continue manually. AI does not change status, calculate SLA, or execute commands. Use a stub in CI. Add a larger agent workflow only if the simple feature is working and the team has time.
