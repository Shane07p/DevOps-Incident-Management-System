# Object design (detailed)

How Settle's code is organised into classes: what each part of the backend is responsible for, which classes
do the work, how they depend on each other, and which rules they enforce. The frontend and the AI service are
described more briefly at the end.

Checked against the `com.settle` backend on PR #317. Based on Utsav Bechara's object design. Companion
documents: [architecture.md](architecture.md) for the big picture, [state-diagrams.md](state-diagrams.md) for
how incidents, escalations, monitors and heartbeats change state, and the
[class diagram](diagrams/class/class-diagram.drawio) for every entity's fields and relationships.

## Contents

1. [How the backend is put together](#1-how-the-backend-is-put-together)
2. [Patterns we use](#2-patterns-we-use)
3. [Modules](#3-modules)
4. [Contracts](#4-contracts)
5. [Frontend](#5-frontend)
6. [AI service](#6-ai-service)
7. [What isn't built](#7-what-isnt-built)

---

## 1. How the backend is put together

The backend is one Spring Boot application, organised by feature first (`auth`, `catalog`, `alert`,
`incident`, `monitor`, …) and then by layer inside each feature (`controller`, `dto`, `entity`, `repository`,
`service`). Shared code sits in `common`.

### A request, from the browser to the database

```mermaid
flowchart LR
  A[Browser, MCP client,<br/>or monitoring tool] --> B[Security filters<br/>JWT, access token,<br/>or tool token]
  B --> C[OrgContextFilter<br/>sets the caller's org]
  C --> D[Controller<br/>validates the DTO]
  D --> E[Service<br/>applies the rules<br/>in a transaction]
  E --> F[Repository]
  F --> G[(PostgreSQL)]
```

1. **Who is calling.** A browser sends a JWT; `JwtUserConverter` checks it against the person's current
   membership, so a disabled member or a changed role takes effect at once. An AI client using MCP sends a
   personal access token; `PersonalAccessTokenFilter` checks it and turns it into the same kind of identity. A
   monitoring tool sends a tool token to `/webhooks/...`; `ToolTokenInterceptor` checks it.
2. **Which organization.** `OrgContextFilter` (or the interceptor, for tools) puts the caller's org into
   `OrgContext` before any transaction opens. Hibernate reads it through `OrgTenantResolver` and adds
   `org_id = ?` to every query on an org-owned table (`@TenantId`). One org can never read another's rows; an id
   from another org simply isn't found (404).
3. **The controller** checks the request body with Bean Validation and hands over to a service. It returns a
   DTO (a Java `record`), never an entity.
4. **The service** applies the rules inside a transaction and uses repositories to read and write.
5. **Errors** are thrown as a small set of exceptions (`NotFoundException`, `ConflictException`,
   `FieldValidationException`, …) and turned into one JSON error shape by `ApiExceptionHandler`. A version
   clash becomes 409. There is deliberately no catch-all handler, so Spring Security's 403 still gets through.

### Work that runs on a schedule

Five workers run in the background: `EscalationWorker`, `MonitorWorker`, `HeartbeatWorker`, `OutboxRelay` and
`IncidentEmbeddingWorker`. They separate discovery, external calls, and writes:

1. **Find what is due, across all orgs.** Workers use `OrgContext.runAsRoot` to discover work.
2. **Do any slow network call with no transaction open**: an HTTP check, a call to the AI service, a publish
   to RabbitMQ. No database connection is held while waiting.
3. **Save tenant-owned work in the item's org and transaction** (`OrgContext.runAs(orgId, …)`).
   A conflict rolls back that item. The outbox relay marks the confirmed event sent by ID in a separate write.

`EmailWorker` is not on a schedule: it listens on the `settle.email` queue, one message at a time, and follows
the same rule. It works inside the message's org, keeps its two short transactions (check, then record) apart
from the call to Resend, and lets RabbitMQ retry a failed send twice before the message goes to
`settle.email.failed`.

---

## 2. Patterns we use

| Pattern | Where | Why |
| --- | --- | --- |
| Controller → service → repository, DTOs as records | Every feature package; `ArchitectureTest` checks it on each build | Rules live in one layer, entities never leak into JSON, and no service needs an interface it has only one implementation of |
| Optimistic locking | `@Version` on `Incident`, `ServiceEntity`, `Postmortem`, `FollowUp`, `UptimeMonitor`, `Heartbeat`, `Runbook`, `TelemetryConnection`. Incident mutations, postmortem edits and reviews, and Grafana settings edits compare the loaded `expectedVersion`. Service updates compare `version` | JPA detects conflicting database writes. The API version checks also catch a stale form submitted after the earlier request has finished |
| Pessimistic row locks | Org row for incident numbers and the last-Admin check; service row for alert grouping, deploys and on-call schedules | Where two requests must queue rather than both succeed, e.g. two alerts for the same service arriving together |
| Transactional outbox | `Outbox` rows written with the change; `OutboxRelay` publishes them to RabbitMQ later | An event is never lost if RabbitMQ is down, and a request never waits on it |
| Observer, after commit | `TimelineEntryListener` (`@PostPersist`) and `IncidentChangeEventListener` (`@TransactionalEventListener(AFTER_COMMIT)`) | Live updates go out only for changes that actually committed |
| Multi-tenancy | `@TenantId`, `OrgContext`, `OrgTenantResolver`; native SQL adds `org_id` itself; user ids in requests are checked with `OrgMembers` | Every org's data stays its own |
| Short transactions around slow calls | `InvestigationService` snapshots inputs and saves the result in two separate transactions. `DraftService` takes one short read snapshot and returns the draft without saving. Both use `TransactionTemplate` and call AI outside a transaction | A slow or failed AI call releases the database connection before waiting |
| Strategy | ai-service `LlmProvider`: `OllamaProvider` in use, `MockProvider` in tests | The agent loop doesn't care which model answers; tests are repeatable |

---

## 3. Modules

Each module below is described the same way: what it does, its main classes, the operations that matter, the
rules it enforces, and where it is tested.

### 3.1 Accounts and organizations (`auth`, `org`, `common.tenancy`)

**What it does.** Sign-up, sign-in (password, Google, GitHub), members and roles, and personal access tokens
for AI clients. It also decides which organization every request belongs to.

| Class | Responsibility |
| --- | --- |
| `AppUser` | A person. Global, not tied to one org: email, display name, password hash (empty for Google/GitHub-only accounts), and a `tokenVersion` that is bumped to cancel old sessions |
| `Organization`, `Membership` | An org has a name, a unique slug and its own incident numbering. A membership links one person to one org with a role (Admin, Engineer, Viewer) and an `enabled` flag. A person belongs to one org |
| `UserIdentity`, `OAuthTicket` | A linked Google or GitHub account, and the short-lived one-time code used to finish a provider sign-in (2 minutes to sign in, 30 to finish signing up) |
| `PersonalAccessToken` | An API token for MCP clients, stored only as a hash, valid for 90 days, revocable |
| `AuthService` | Signs people in and issues 1-hour JWTs; logging out bumps `tokenVersion` |
| `SignupService`, `OAuthSignInService` | Create the person, the org and the first Admin membership together, retrying if the chosen slug was taken meanwhile. After creation commits, write the signup audit in a separate transaction in the new org. OAuth handles Google and GitHub identities |
| `UserAdminService` | Add members, change roles, disable and enable |
| `ProfileService`, `ProfileController` | A person's own profile, for every role: change their name, and change their password by giving the current one (D51). A password change revokes existing sign-in JWTs and hands this tab a new token. A sign-in must issue a token for the credential version it checked; a personal access token may read the profile but not change it |
| `PersonalAccessTokenService`, `PersonalAccessTokenFilter` | Create, revoke and check tokens; turn a valid token into an identity with the owner's current role |
| `OrgContext`, `OrgContextFilter`, `OrgTenantResolver`, `OrgMembers` | Hold the current org for the request, give it to Hibernate, and check that user ids in a request belong to it |

**Rules it enforces.**
- An org always keeps at least one enabled Admin, and an Admin can't disable themselves. The check runs under a lock on the org row, so two Admins can't remove each other at once.
- Changing someone's role or disabling them cancels their existing sessions straight away.
- A token never has more rights than its owner has now.
- A rename or password change is one `UPDATE` of just those columns, so it can never write back an older
  `tokenVersion` and undo a sign-out committed meanwhile. The password changes only while the old hash is still
  the one just checked, and guessing it shares the sign-in rate limit.

**Tests.** `AuthControllerTest`, `ProfileControllerTest`, `SignupServiceTest`, `OAuthSignInServiceTest`, `UserAdminControllerTest`,
`LastAdminRaceTest`, `DisabledMemberTest`, `PersonalAccessTokenTest`, `OrgIsolationTest`, `SecurityMatrixTest`.

### 3.2 Service catalog (`catalog`)

**What it does.** The services an org runs, their SLA targets, who owns them, who is on call, which services
depend on which, and runbooks.

| Class | Responsibility |
| --- | --- |
| `ServiceEntity`, `SlaTarget` | A service with an owner, an optional fallback contact, a criticality, an optional public name for the status page, a telemetry label, and one response and resolution target for each severity (SEV1 to SEV4) |
| `ServiceCatalogService` | Create, edit and publish services, with version checks; looks up the service and targets a new incident needs |
| `OnCallShift`, `OnCallService` | Shifts per service; `resolveAssignee(service, at)` returns whoever's shift covers that moment, or the fallback contact |
| `ServiceDependency`, `ServiceMapService` | "Service A depends on B" links, the service map with each service's health, and the blast radius (everything that depends on a service, directly or not) |
| `Runbook`, `RunbookService` | A titled, ordered list of steps per service |

**Rules it enforces.**
- Every service has targets for all four severities, and the resolution target is never shorter than the response target.
- Shifts on one service can't overlap, and their responders must be enabled members of the org.
- A service can't depend on itself, and the blast-radius walk stops at cycles.

**Tests.** `ServiceControllerTest`, `OnCallServiceTest`, `ServiceOnCallControllerTest`,
`ServiceDependencyControllerTest`, `RunbookControllerTest`.

### 3.3 Alert intake (`alert`)

**What it does.** Receives alerts from monitoring tools and from Settle's own monitors, drops repeats, and
either opens an incident or attaches the alert to one that is already open.

| Class | Responsibility |
| --- | --- |
| `MonitoringTool`, `ToolService` | A registered tool and its token (stored as a hash) |
| `ToolTokenInterceptor`, `AlertIntakeService` | Check the tool's token and rate limit, and set the org, before the request body is read |
| `AlertService` | The intake pipeline, used for webhooks, Grafana alerts and internal monitor alerts alike |
| `AlertDeduplicationService` | Finds an alert already received with the same source and event id |
| `AlertCorrelationService` | Finds an incident that isn't resolved or closed with the same service, source and correlation key |
| `GrafanaAlertService` | Turns Grafana's alert format into Settle's |
| `Alert` | The stored alert: source, event id, correlation key, the incident it belongs to, and whether it opened it (NEW) or joined it (ATTACHED) |

**How an alert is handled** (`AlertService.receive`).
1. **Lock the service row**, so two alerts for the same service are handled one after the other.
2. **Check for a repeat.** The same source and event id with the same content returns the alert already
   saved; with different content it is a conflict (409).
3. **Look for an incident to join:** same service, same source, same correlation key, and not resolved or
   closed. If there's none, open a new incident.
4. **Save the alert and add a timeline entry.** A unique index on (org, source, event id) is the last guard
   against duplicates.

**Rule.** Alerts are grouped only by an explicit correlation key. A similar title or the same service name is
not enough.

**Tests.** `AlertWebhookTest`, `AlertGroupingTest`, `AlertWebhookOrgTest`, `GrafanaAlertIntakeTest`,
`RateLimitTest`.

### 3.4 Incidents and the timeline (`incident`)

**What it does.** The incident itself: declaring it, acknowledging it, moving it through its statuses,
severity, ownership and roles, and the timeline that records all of it.

| Class | Responsibility |
| --- | --- |
| `Incident` | Status, severity and the highest severity it ever had, the Lead (assignee), Comms and Ops, the SLA targets copied at creation, creation, acknowledgement and resolution times, and a version |
| `TimelineEntry` | One event or comment on the incident. Never edited: a correction is a new entry that points at the one it corrects. Database triggers refuse updates and deletes |
| `TransitionPolicy` | `isLegal(from, to)`: the eight allowed status moves, nothing else |
| `SlaCalculator` | `isBreached(start, stopOrNow, targetMinutes)` and `dueAt(start, targetMinutes)`. Reaching a target exactly is not a breach |
| `IncidentService` | Every incident operation; see below |
| `IncidentController` | The `/api/incidents` endpoints, one per kind of change (status, severity, assignee and roles are separate) |

**Key operations of `IncidentService`.**
- `createIncident` / `createIncidentFromAlert`: copy the service's targets, take the org's next incident
  number under a lock, assign whoever is on call, write the timeline and audit entries, notify, and start
  escalation.
- `acknowledgeIncident`: only from OPEN; the person who acknowledges becomes Lead, the response clock stops,
  escalation is cancelled.
- `transitionIncident`: any other status change. It refuses ACKNOWLEDGED (that has its own endpoint), needs a
  recovery note for RESOLVED, and checks the postmortem before CLOSED.
- `changeSeverity`, `reassignIncident`, `assignRole`: each with its own version check and timeline entry. A
  warning, not a refusal, when one person holds two roles on a SEV1 or SEV2.
- `addComment`, `addEvidence`, `correctTimelineEntry`: timeline entries only, no version needed, allowed even
  after the incident is closed.
- `linkDeployment`, `searchIncidents`.

**Tests.** `TransitionPolicyTest`, `TransitionPolicyPropertyTest`, `SlaTest`, `SlaPropertyTest`,
`IncidentControllerTest`, `AcknowledgeRaceTest`, `ReassignRaceTest`, `IncidentRoleRaceTest`,
`IncidentCreationRollbackTest`, `CommentConcurrencyTest`.

### 3.5 Escalation and notifications (`incident`, `notification`)

**What it does.** If nobody acknowledges an incident in time, notifies the next person in the service's
escalation policy, records every notification, and emails each one (D47).

| Class | Responsibility |
| --- | --- |
| `EscalationPolicy`, `EscalationStep` | Per service: who to notify, in order, and how long to wait before each |
| `EscalationTask`, `EscalationTaskStep` | Per incident: a copy of the policy's steps taken when the incident opened, the current step, the next deadline, and the state (PENDING, CANCELLED, EXHAUSTED) |
| `EscalationService` | Starts and cancels tasks and runs one step: notify, write the timeline, move on or finish |
| `EscalationWorker` | On a schedule, runs each overdue step in its own transaction |
| `Notification`, `NotificationService` | The in-app notifications behind the bell. Written in the same transaction as the change that caused them, so they roll back together; each one also writes a `NOTIFICATION_CREATED` outbox event, its email |
| `Outbox`, `OutboxRelay` | Events waiting for RabbitMQ, and the job that publishes them to `settle.events` and marks each SENT once the broker confirms and routes it |
| `EmailWorker` | Consumes `settle.email`: checks the notification in its org, reads the recipient's current address, sends through Resend outside any transaction, and records the outcome. One consumer at a time |
| `ResendEmailClient` | The HTTP call to Resend, with a deadline covering headers and body and an idempotency key per message. Failure logs omit the key and address |
| `EmailDelivery` | One row per message: SENT, SKIPPED (email off, the org not in `MAIL_ALLOWED_ORGS`, or the person disabled) or FAILED (three refusals, then `settle.email.failed`) |

**Rules it enforces.**
- Escalation notifies; it never changes the assignee.
- Each step bumps the incident's version, so a conflicting acknowledgement or escalation attempt rolls back without a partial change.
- Deadlines are stored in the database, so a restart doesn't lose or repeat a step.
- The worker checks `EmailDelivery` before sending a redelivery. Resend's idempotency key covers repeated calls within its retention window, including a retry before the local outcome commits.

The full lifecycle is in [state-diagrams.md §2](state-diagrams.md#2-escalation-task).

**Tests.** `EscalationServiceTest`, `EscalationWorkerTest`, `EscalationIntegrationTest`, `NotificationTest`,
`OutboxRelayTest`, `OutboxRelayPublishTest`, `EmailDeliveryTest`, `ResendEmailClientTest`.

### 3.6 Postmortems and follow-ups (`postmortem`, `followup`)

**What it does.** The write-up after an incident, its review, and the action items that come out of it.

| Class | Responsibility |
| --- | --- |
| `Postmortem`, `PostmortemService` | One postmortem per incident: six text sections, an author, a reviewer, DRAFT or REVIEWED. `requireReviewedForClosure` is the check `transitionIncident` calls before closing |
| `FollowUp`, `FollowUpService` | An action item (corrective or preventive) with an owner, a due date and a status (OPEN, IN_PROGRESS, DONE) |

**Rules it enforces.**
- A SEV1 or SEV2 incident (judged by the highest severity it ever reached, so a downgrade can't skip this)
  can't close until its postmortem is reviewed.
- The author can't review their own postmortem, and editing it afterwards needs a new review.
- A follow-up's owner must be an enabled member of the org, and its due date can't be in the past.

**Tests.** `PostmortemTest`, `PostmortemConcurrencyTest`, `FollowUpControllerTest`.

### 3.7 AI features (`investigation`, `incident`, `common.ai`)

**What it does.** Four kinds of suggestion: similar past incidents, an AI investigation with suggested actions,
drafts (summary, status update, postmortem), and a severity hint on the declare form. All of them are optional:
if the AI service is off or slow, Settle works without them.

| Class | Responsibility |
| --- | --- |
| `AiServiceHttp` | The one HTTP client for ai-service: base URL, timeouts, and how a failure is reported. `AiEmbeddingClient`, `AiInvestigationClient`, `AiDraftClient` and `TriageHintService` use it |
| `IncidentEmbeddingService`, `IncidentEmbeddingWorker` | Store a 768-number embedding for each incident in PostgreSQL (pgvector); retry in the background when the AI service was unavailable |
| `IncidentSimilarityService` | Similar past incidents (up to 3 from the same org with similarity of 0.70 or more), the duplicate warning, and search by meaning |
| `InvestigationService` | Gathers the evidence (timeline, deploys, logs, metrics), asks ai-service to investigate, keeps only hypotheses whose cited evidence is real, and records each accept or reject decision once |
| `Investigation`, `InvestigationHypothesis`, `InvestigationEvidence`, `InvestigationAction` | One investigation run, its ranked hypotheses with their evidence, and its suggested actions with the human decision |
| `DraftService` | Reads a short snapshot, asks for a draft without a transaction open, removes invented incident and timeline references, and returns a DTO without persisting a draft |
| `TriageHintService` | A suggested severity, and a service only if it is one of the org's |

**Rules it enforces.**
- The AI never changes an incident. Accepting a suggested action records a decision and runs nothing.
- No database transaction is open while ai-service works.
- When ai-service is off: similar incidents and search come back empty; investigations, drafts and triage
  answer 503 and the screens say the AI is unavailable.

**Tests.** `InvestigationServiceTest`, `InvestigationIntegrationTest`, `InvestigationTransactionTest`,
`DraftIntegrationTest`, `DraftTransactionTest`, `IncidentSimilarityTest`, `IncidentEmbeddingTest`,
`TriageHintServiceTest`.

### 3.8 Public status page (`statuspage`)

**What it does.** A page anyone can open (`/status/<org slug>`) showing the org's public services, their uptime
over 90 days, and the updates the team chose to publish.

| Class | Responsibility |
| --- | --- |
| `PublicUpdate`, `PublicUpdateService` | A customer-facing update on an incident. Admins and Engineers who are the incident's Lead or Comms may publish, for a service shown on the status page |
| `PublicStatusService` | Builds the page for an org slug: public services, daily uptime, active and recent incidents. Never shows internal titles, comments or names |

**Tests.** `PublicStatusTest`, `SecurityMatrixTest`.

### 3.9 Uptime monitors and heartbeats (`monitor`, `heartbeat`)

**What it does.** Settle's own checks. An uptime monitor calls a URL every 30 seconds to once a day and opens
an incident after 1 to 100 failures in a row. A heartbeat waits for a job to call Settle and opens an incident
when the call doesn't come.

| Class | Responsibility |
| --- | --- |
| `UptimeMonitor`, `MonitorCheckResult` | The monitor (URL, expected status, interval, failure threshold, failure count, active alert) and each check's result |
| `MonitorWorker`, `HttpProbe`, `MonitorCheckRecorder` | Find due monitors, run the HTTP check with no transaction open, then record the result in its own transaction, dropping it if the monitor changed meanwhile |
| `MonitorTargetGuard`, `GuardedDnsResolver` | Refuse private, loopback and link-local addresses, both when the monitor is saved and when the connection is made, so DNS can't be changed to point a check at an internal address |
| `Heartbeat`, `HeartbeatService`, `HeartbeatWorker`, `HeartbeatRecorder` | The heartbeat (interval, grace period, ping token, deadlines, active alert), its public ping endpoint, and the worker that notices missed pings |

**Rules it enforces.** One alert per outage, however long it lasts. Recovery marks the alert recovered but
leaves the incident open for a person to resolve. Both lifecycles are drawn in
[state-diagrams.md](state-diagrams.md#3-uptime-monitor).

**Tests.** `MonitorCheckTest`, `MonitorWorkerTest`, `HttpProbeTest`, `MonitorTargetGuardTest`,
`HeartbeatTest`, `HeartbeatScheduleTest`, `HeartbeatRecorderTest`, `HeartbeatWorkerTest`.

### 3.10 Deployments (`deploy`)

**What it does.** Records each deploy a pipeline reports, so an incident can show what changed shortly before
it started.

| Class | Responsibility |
| --- | --- |
| `Deployment`, `DeploymentService`, `DeployWebhookController` | A deploy (service, version, commit, author, time), received on `/webhooks/deploys` with a tool token. The service row is locked so a repeated report is recorded once |
| `IncidentDeployment` | A deploy a responder linked to an incident by hand |

`DeploymentRepository.findForIncident` returns the deploys linked by hand plus those to the incident's service in
the two hours before it began.

**Tests.** `DeployWebhookTest`, `DeployWebhookOrgTest`, `DeployConcurrencyTest`.

### 3.11 Live updates (`event`)

**What it does.** Keeps open pages current without refreshing, using server-sent events.

| Class | Responsibility |
| --- | --- |
| `EventController`, `EventStreamService` | Open a stream for a signed-in person (at most 5 per person, each for up to 30 minutes) and send "incident changed" to everyone in that org. Every 25 seconds it checks each stream's credential and closes streams whose session, token or membership is no longer valid |
| `TimelineEntryListener`, `IncidentChangeEventListener` | Every new timeline entry raises an event, which is sent only after the transaction commits |

**Tests.** `EventControllerTest`, `EventStreamServiceTest`, `LiveUpdatesTest`, `TimelineChangePublicationTest`.

### 3.12 Audit log (`audit`)

**What it does.** A record of administrative and security actions (members, roles, services, tokens, settings),
kept apart from the incident timeline.

| Class | Responsibility |
| --- | --- |
| `AuditEntry`, `AuditService` | Append to the caller's transaction. Normal audited changes commit with their entry. Signup supplies a separate transaction after creation so the audit runs in the newly created org. Database triggers refuse updates and deletes |
| `AuditQueryService`, `AuditController` | Admins read the log, 50 entries a page, newest first, filtered by item, person or time |

**Tests.** `AuditServiceTest`, `AuditControllerTest`.

### 3.13 Telemetry (`telemetry`)

**What it does.** Reads an org's own logs and metrics from its Grafana Cloud stack (Loki and Prometheus) for the
incident page and the logs and metrics screens.

| Class | Responsibility |
| --- | --- |
| `TelemetryConnection`, `TelemetryConnectionService` | The org's Grafana URLs, label names and read token, one per org. Log lines may name the service in their own label (`logServiceLabel`, for Grafana Cloud's `service_name`); left empty they use the metrics' label |
| `TokenCipher` | Encrypts the token with AES-256-GCM under `TELEMETRY_SECRET_KEY`; it is never returned to the browser |
| `TelemetryService` | Log queries (up to 24 hours and 1,000 lines) and four metrics (request rate, error rate, p50 and p95 latency) |
| `TelemetryHttp` | The HTTP client, using the same address guard as the monitors |

Saving an existing connection requires the version from the GET or previous save. A first save omits
`expectedVersion`. A conflict returns 409, and the page reloads the saved configuration.

**Tests.** `TelemetryConnectionTest`, `TelemetryServiceTest`, `TelemetryHttpTest`, `TokenCipherTest`.

### 3.14 Insights (`insights`)

**What it does.** The numbers behind the Insights page over the last 7, 30 or 90 days:
- incident counts, by severity and by service;
- mean, median and 90th-percentile time to acknowledge and to resolve;
- how often each SLA target was breached;
- follow-up progress;
- how many notifications went out outside working hours (Monday to Friday, 9:00 to 18:00 IST).

`InsightsService` computes them and `InsightsController` serves them at `GET /api/insights?days=`.

**Tests.** `InsightsControllerTest`, `InsightsServiceTest`, `InsightsOrgTest`.

### 3.15 Key operations and associations

`+` marks a public operation and `-` a private one. Multiplicities describe the persisted links unless
a row describes an event or DTO. The [class diagram](diagrams/class/class-diagram.drawio) lists entity attributes.

| Module and class | Selected operations | Relationships |
| --- | --- | --- |
| Auth and org · `AuthService`, `SignupService` | `+ login(request: LoginRequest): LoginResponse`, `+ signup(request: SignupRequest): LoginResponse` | A global `AppUser` has 0..1 membership. Each membership links one user to one org and holds their role. An org has 0..* memberships |
| Profile · `ProfileService` | `+ rename(userId: long, orgId: long, displayName: String): ProfileResponse` | The service changes the authenticated member's global user and appends an audit entry in the member's org |
| Catalog · `ServiceCatalogService`, `RunbookService` | `+ updateStatusPage(id: Long, request: UpdateServiceStatusPageRequest, actorId: Long): ServiceResponse`, `+ list(serviceId: Long): List<RunbookResponse>` | A service has one owner, 0..1 fallback contacts, one configured SLA target per severity, and 0..* runbooks. Each dependency links one service to its prerequisite |
| On-call · `OnCallService` | `+ resolveAssignee(service: ServiceEntity, at: Instant): AppUser` | Each shift belongs to one service and one responder. A service has 0..* shifts. Resolution may return null when there is neither a covering shift nor a fallback |
| Alert · `AlertService`, `AlertCorrelationService` | `+ processAlert(tool: MonitoringTool, request: AlertRequest): AlertAcceptedResponse`, `+ findMatchingIncident(serviceId: Long, source: String, correlationKey: String): Optional<Incident>` | Each accepted alert belongs to one incident and one service. An incident may have 0..* alerts |
| Incident · `Incident`, `IncidentService` | `+ acknowledge(acknowledger: AppUser, now: Instant): void`, `+ transitionIncident(incidentId: Long, request: TransitionRequest, actorId: Long): IncidentResponse` | An incident has one service, 0..1 reporter, and 0..1 user for each role. Each timeline entry belongs to one incident, has 0..1 actors, and may correct 0..1 entries in the same incident |
| Escalation · `EscalationService` | `+ createTaskForIncident(incident: Incident, now: Instant): void`, `+ executeEscalationStep(taskId: Long, now: Instant): boolean` | An incident has 0..1 escalation tasks. The task owns copied steps. A policy belongs to one service and owns its configured steps |
| Notification · `EmailWorker` | `+ deliver(message: Message): void` | Each notification has one recipient and 0..1 incidents. A notification-created outbox message carries the org and notification IDs. Each delivery row references one notification and identifies one message |
| Postmortem · `PostmortemService` | `+ review(incidentId: Long, expectedVersion: long, actorId: Long): PostmortemResponse`, `+ requireReviewedForClosure(incident: Incident): void` | An incident has 0..1 postmortems. A postmortem has one author and 0..1 reviewers |
| Follow-up · `FollowUpService` | `+ update(followUpId: Long, request: UpdateFollowUpRequest, actorId: Long): FollowUpResponse` | An incident has 0..* follow-ups. Each has one owner from the incident's org |
| AI · `InvestigationService`, `DraftService` | `+ investigate(incidentId: Long, actorId: Long): InvestigationResponse`, `+ generateDraft(incidentId: Long, kind: DraftKind): DraftResponse` | An incident has 0..* investigation runs. Each run owns its hypotheses and suggested actions. A hypothesis owns its evidence references. Drafts are response DTOs |
| Public status · `PublicUpdateService`, `PublicStatusService` | `+ publish(incidentId: Long, request: PublicUpdateRequest, actorId: Long): PublicUpdateResponse`, `+ statusPage(slug: String): PublicStatusResponse` | One incident has 0..* public updates, each with one author. The public view selects incidents with updates for published services |
| Uptime · `MonitorCheckRecorder` | `+ record(due: DueMonitor, outcome: ProbeOutcome, checkedAt: Instant): boolean` | A monitor belongs to one service and has 0..* check results. Each result keeps the service checked at the time; the monitor has 0..1 active alert IDs |
| Heartbeat · `HeartbeatService`, `HeartbeatRecorder` | `+ ping(token: String): HeartbeatPingResponse`, `+ recordPing(heartbeatId: Long, pingedAt: Instant): HeartbeatPingResponse` | A heartbeat belongs to one service, owns one ping token, and has 0..1 active alert IDs |
| Deploy · `DeploymentService` | `+ processDeploy(tool: MonitoringTool, request: DeployWebhookRequest): DeployWebhookResponse` | Each deployment belongs to one service. An incident and a deployment can be joined once through `IncidentDeployment`; either side can have 0..* such links |
| Events · `TimelineEntryListener`, `EventStreamService` | `+ persisted(entry: TimelineEntry): void`, `+ broadcastIncidentChanged(orgId: Long, incidentId: Long): void` | A timeline insert raises an event with one org and one incident. After commit the listener sends it to that org's 0..* streams |
| Audit · `AuditService` | `+ record(actor: AppUser, action: AuditAction, itemType: AuditItemType, itemId: long, details: String): AuditEntry` | An entry belongs to one org, references an item by type and ID, and has 0..1 actors |
| Telemetry · `TelemetryConnectionService` | `+ save(request: TelemetryConnectionRequest, actorId: long): TelemetryConnectionResponse`, `- requireVersion(connection: TelemetryConnection, expectedVersion: Long): void` | Each org has 0..1 connections. A connection's `updatedBy` refers to exactly one `AppUser`. From the user end there may be 0..* such references |
| Insights · `InsightsService` | `+ getInsights(days: int): InsightsResponse` | The response aggregates the current org's incidents, follow-ups, and notifications over a half-open time range |

---

## 4. Contracts

The domain rules from [AGENTS.md](../../AGENTS.md#domain-rules), written as what must hold before an operation,
what is true after it, and where that is enforced and tested.

| Rule | Precondition | Postcondition or invariant | Enforced in | Tested by |
| --- | --- | --- | --- | --- |
| SLA targets are fixed | The service has a target for the severity | The incident holds its own copy; later edits to the service, severity changes, alerts and reassignment don't change it | `IncidentService.createIncident`, `Incident` | `IncidentTest`, TC-FR-16.3a |
| Both clocks start at creation | — | Response stops at the first accepted acknowledgement; resolution stops at RESOLVED. Acknowledging doesn't stop the resolution clock | `Incident.acknowledge`, `transitionIncident` | `AcknowledgeTest`, `SlaTest` |
| A breach means going over | Start, cutoff and target are available | Elapsed equal to the target is met; any greater duration is a breach | `SlaCalculator.isBreached` | `SlaTest`, `SlaPropertyTest` |
| First acknowledger leads | Incident OPEN; caller's version current | Caller is the assignee; any second acknowledgement gets 409 | `IncidentService.acknowledgeIncident` | `AcknowledgeRaceTest`, TC-ACK-OWNER |
| Escalation notifies only | Task PENDING, incident OPEN, step due | Responder notified; assignee unchanged; incident version bumped | `EscalationService.executeEscalationStep` | `EscalationIntegrationTest` |
| Only legal transitions | Caller's version current | Status changes only along the eight allowed moves | `TransitionPolicy.isLegal`, `transitionIncident` | `TransitionPolicyTest`, `TransitionPolicyPropertyTest` |
| Closing a major incident needs a review | Highest severity SEV1 or SEV2 | Closes only if the postmortem is REVIEWED | `PostmortemService.requireReviewedForClosure` | `PostmortemTest` |
| Comments don't contend | An Admin or Engineer can access the incident | A comment is its own timeline row; it neither needs nor bumps the incident's version, and is allowed after CLOSED | `IncidentService.addComment` | `CommentConcurrencyTest`, `IncidentControllerTest.commentsAreAllowedOnClosedIncidents` |
| Timeline and audit are append-only | — | Nothing is edited or deleted; a correction is a new linked entry | `correctTimelineEntry`; database triggers | `DatabaseSchemaTest` |
| Alerts group by correlation key | A valid tool token | Repeats return the saved alert; changed content is 409; only the same service, source and key join an incident | `AlertService.receive` | `AlertGroupingTest`, `AlertWebhookTest` |
| AI never changes incident state | Authorized responder requests an investigation, draft, or decision | Investigation results and decisions record advice. The incident lifecycle, SLA and escalation rules remain deterministic | `InvestigationService.decideAction`, `DraftService.generateDraft` | `InvestigationIntegrationTest.acceptAndRejectActionsAreAttributedOnTimelineAndExecuteNothing`, `DraftIntegrationTest.eachDraftKindReturnsItsExpectedShapeWithoutSavingAnything` |
| The backend decides | — | Every request is checked on the server, including its role and its org | `SecurityConfig`, `OrgContext` | `SecurityMatrixTest`, `OrgIsolationTest` |
| UTC timestamps and comparisons | The application reads time or stores an event | The JVM zone and injected clock are UTC; day-based rules use the UTC date and the frontend formats times in IST | `IncidentManagementApplication`, `FollowUpService.create` | `IncidentManagementApplicationTests` checks the clock zone; `ArchitectureTest` checks clock usage; `FollowUpControllerTest` checks a UTC day boundary |
| AI is optional and called by the backend | The incident is accessible. The AI service is unset, unavailable or exceeds its timeout | Investigation and drafting return 503 and the incident and postmortem remain usable. The backend sends a snapshot; persistence stays in the backend | `InvestigationService.investigate`, `DraftService.generateDraft`, `AiServiceHttp` | `InvestigationIntegrationTest`, `DraftIntegrationTest`, `IncidentAIPanel.test.tsx`, `PostmortemPage.test.tsx` |
| Evidence provenance | A recording is captured from the running demo scenario | The recording includes scenario metadata. Scripted evaluation fixtures are identified as synthetic in the evaluation report | `ai-service/record_scenario.py`, `ai-service/ai_evaluation.py` | `test_recordings.py::test_metadata_matches_scenario_definition`, `test_ai_evaluation.py` checks provenance fields in the report |

---

## 5. Frontend

A React single-page app.

- **Routing** (`router.tsx`): public pages (landing, sign-in, sign-up, `/status/<slug>`) are separate from
  signed-in pages, which sit inside `RequireAuth` and the app shell. Pages only Engineers or Admins may use,
  such as declaring an incident, have their own role guard. The guard only hides what the server would
  refuse anyway.
- **Talking to the API** (`api/client.ts`): `apiFetch` adds the token, handles a 401 for the current token, including a password change in progress, turns
  the backend's error shape into `ApiRequestError`, and checks every response against a Zod schema, so a
  contract mismatch fails loudly instead of rendering wrong data.
- **Data** is fetched with TanStack Query under fixed keys (`['incident', id]`, `['services']`, …). Changes
  that update versioned records send the loaded version where the API requires it. Incident comments, evidence and corrections append timeline rows.
- **Live updates** (`useLiveUpdates`): one server-sent-events stream per signed-in page refreshes the
  affected queries when an incident changes, and reconnects with backoff if the stream drops.

## 6. AI service

A separate FastAPI service that only the backend calls, and that never writes to the database.

- **`main.py`**:
  - `/embed` (embeddings through Ollama);
  - `/triage` (severity hint);
  - `/investigate` (the agent loop);
  - `/draft` (summaries, status updates, postmortems);
  - `/health`.
- **Agent loop** (`agent_loop.py`, `agent_tools.py`): investigates using only the evidence the backend sent.
  Its default limits are 5 tool steps, 15 seconds and 4,000 tokens, and drops any hypothesis that cites evidence
  that doesn't exist.
- **Providers** (`providers.py`): `OllamaProvider` for real runs, `MockProvider` for tests.
- **MCP server** (`mcp_server.py`): a separate process that lets an AI client use Settle with the person's
  access token:
  - 8 read tools;
  - 2 write tools, `add_comment` and `acknowledge`, checked by the backend like any other request.

## 7. What isn't built

- **Other external channels.** Email is built (D47); SMS, phone calls and chat webhooks are not, and nobody can
  turn email off for themselves yet.
- **Changing your email, and resetting a forgotten password.** Both need a verification email, so the profile
  changes only the name and the password (D51).
- **Verified email addresses.** Nobody proves they own the address they sign up with, so email goes only to orgs
  listed in `MAIL_ALLOWED_ORGS` (D47).
- **Resending a failed email.** The application has no replay action. Requeuing a message with a FAILED
  delivery record gets the same terminal rejection.
- **Linking related incidents.** Incidents are grouped only by correlation key. Nothing suggests or links
  incidents in other services, even when the service map shows a dependency.
- **`OutboxStatus.FAILED`** is defined but never set. Escalation events written before the email worker existed
  stay PENDING, since nothing consumes them.
