# Use cases

Who uses Settle and what for: the actors, the use case diagrams, every use case with its requirements and
where it is built, and full descriptions of the six use cases at the core of incident response. Checked
against the code on 3 December 2026 (PR #317 at `886d706`). Roles and endpoints are those
`SecurityMatrixTest` checks for every role, so the diagrams show what the server actually allows. The
requirements are in [srs.md](srs.md), the stories in [user-stories.md](user-stories.md), and what is not
built in [requirements-not-completed.md](requirements-not-completed.md).

The diagrams' source is [diagrams/use-case/use-cases.puml](../2-design/diagrams/use-case/use-cases.puml) (PlantUML, four
diagrams in one file). After changing it, run `java -jar plantuml.jar -tsvg docs/2-design/diagrams/use-case/use-cases.puml`
and then repeat with `-tpng`.

## 1. Actors

| Actor | Who or what | How it reaches Settle |
| --- | --- | --- |
| Visitor | Anyone not signed in | The landing, sign-up and sign-in pages, and an org's public status page |
| Viewer | A member with the Viewer role. Every member can do what a Viewer can | The web app, signed in |
| Engineer | A member who responds to incidents. Can do all a Viewer can | The web app |
| Admin | A member who configures the org. Can do all an Engineer can | The web app |
| AI assistant | An AI client such as Claude or Cursor, acting for one person | The MCP server, with that person's personal access token |
| Monitoring tool | Grafana alerting or any tool an Admin registered | `/webhooks/alerts` or `/webhooks/grafana`, with the tool's token |
| Deploy pipeline | A CI job, or the demo shop's bad-deploy fault | `/webhooks/deploys`, with a tool token |
| Scheduled job | A cron job or backup task that reports it ran | Its heartbeat's ping URL, with the heartbeat's token |
| Scheduler | The backend's own timers | `EscalationWorker`, `MonitorWorker`, `HeartbeatWorker`, `OutboxRelay` |
| AI service (secondary) | Settle's `ai-service` with a local Ollama model | Called by the backend only |
| Resend email (secondary) | The email API | Called by the backend's `EmailWorker` |

## 2. Diagrams

The overview groups the use cases by area. The three diagrams after it show each use case.

![Use case overview](../2-design/diagrams/use-case/use-cases-overview.svg)

![Use cases 1 of 3: access and following incidents](../2-design/diagrams/use-case/use-cases-members.svg)

![Use cases 2 of 3: responding and learning](../2-design/diagrams/use-case/use-cases-respond.svg)

![Use cases 3 of 3: administration and automatic work](../2-design/diagrams/use-case/use-cases-admin.svg)

## 3. All use cases

Primary actor is the lowest role that may perform the use case; every higher role may too. Status is checked
against the code. "Built" means the endpoint and its page exist and have tests (see
[traceability.csv](../4-testing/traceability.csv) for each requirement's check).

| ID | Use case | Primary actor | Requirements | Endpoint or component | Page | Status |
| --- | --- | --- | --- | --- | --- | --- |
| UC-01 | Sign up and create an organization | Visitor | FR-01.4 | `POST /api/auth/signup`, `POST /api/auth/oauth/signup` | `/signup` | Built |
| UC-02 | Sign in with a password, Google or GitHub | Visitor | FR-01.1, D50 | `POST /api/auth/login`, `POST /api/auth/oauth/exchange` | `/login` | Built |
| UC-03 | View the public status page | Visitor | FR-21 | `GET /api/public/status/{slug}` | `/status/{slug}` | Built |
| UC-04 | Change own name or password | Viewer | FR-01.7 | `PATCH /api/me/profile`, `PUT /api/me/password` | `/profile` | Built |
| UC-05 | Manage own access tokens | Viewer | FR-23 | `GET`, `POST /api/me/tokens`, `DELETE /api/me/tokens/{id}` | `/tokens` | Built |
| UC-06 | View incidents, timeline and SLA clocks | Viewer | FR-02, FR-08, FR-16, FR-12.3 | `GET /api/incidents`, `GET /api/incidents/{id}`, `GET /api/events` (live updates) | `/incidents`, `/incidents/{id}` | Built |
| UC-07 | Search past incidents | Viewer | FR-17, AI-1 | `GET /api/incidents/search`, `GET /api/incidents/{id}/similar` | `/history` | Built |
| UC-08 | View services, the service map and blast radius | Viewer | FR-14, FR-24 | `GET /api/services`, `GET /api/service-map`, `GET /api/services/{id}/blast-radius` | `/services`, `/service-map` | Built |
| UC-09 | View alerts, monitors, heartbeats, logs and metrics | Viewer | FR-03, FR-22, FR-26, FR-27 | `GET /api/alerts`, `/api/monitors`, `/api/heartbeats`, `/api/telemetry/logs`, `/api/telemetry/metrics` | `/alerts`, `/monitors`, `/heartbeats`, `/logs`, `/metrics` | Built |
| UC-10 | View insights, postmortems and follow-ups | Viewer | FR-12.1, FR-11 | `GET /api/insights`, `GET /api/incidents/{id}/postmortem`, `GET /api/follow-ups` | `/insights`, `/follow-ups` | Built |
| UC-11 | Read notifications | Viewer | FR-07.1 | `GET /api/notifications`, `POST /api/notifications/{id}/read` | The bell | Built |
| UC-12 | Declare an incident | Engineer | FR-02.1, FR-02.2 | `POST /api/incidents` (and `GET /api/incidents/duplicate-check`) | `/incidents/new` | Built; a customer-report source is not recorded (FR-02.3) |
| UC-13 | Copy SLA targets and assign on-call | (included) | FR-05.1, FR-15.2, FR-16 | `IncidentService.createIncident`, `OnCallService.resolveAssignee` | | Built |
| UC-14 | Suggest a severity (AI triage hint) | Engineer | AI-4 | `POST /api/incidents/triage-hint` | Declare form | Built |
| UC-15 | Acknowledge | Engineer | FR-06, FR-07.4, FR-16.2 | `POST /api/incidents/{id}/acknowledge` | Incident page | Built |
| UC-16 | Change status | Engineer | FR-06.3, FR-06.4, FR-10.2 | `POST /api/incidents/{id}/transitions` | Incident page | Built |
| UC-17 | Check the reviewed postmortem before closing | (extends UC-16) | FR-11.1, D17 | `PostmortemService.requireReviewedForClosure` | | Built |
| UC-18 | Change severity | Engineer | FR-04.2 | `PUT /api/incidents/{id}/severity` | Incident page | Built |
| UC-19 | Reassign and give incident roles | Engineer | FR-05.2 to FR-05.5 | `PUT /api/incidents/{id}/assignee`, `PUT /api/incidents/{id}/roles` | Incident page | Built (people only; no teams) |
| UC-20 | Comment, correct and add evidence | Engineer | FR-08.3, FR-09, FR-20.1 | `POST /api/incidents/{id}/comments`, `/evidence`, `/deploys/{deployId}`, `/timeline/{entryId}/corrections` | Incident page | Built |
| UC-21 | Investigate with AI and accept or reject actions | Engineer | FR-18, FR-19, AI-2 | `POST /api/incidents/{id}/investigations`, `POST /api/investigations/{id}/actions/{actionId}/decision` | AI panel | Built |
| UC-22 | Draft text with AI | Engineer | FR-11.4, AI-3 | `POST /api/incidents/{id}/drafts` | AI panel, public update form, postmortem | Built |
| UC-23 | Post a public update | Engineer as the incident's Lead or Comms, or an Admin | FR-21 | `POST /api/incidents/{id}/public-updates` | Incident page | Built |
| UC-24 | Write and review a postmortem | Engineer | FR-11.1, FR-11.2 | `PUT /api/incidents/{id}/postmortem`, `POST /api/incidents/{id}/postmortem/review` | `/incidents/{id}/postmortem` | Built |
| UC-25 | Manage follow-ups | Engineer | FR-11.3 | `POST /api/incidents/{id}/follow-ups`, `PUT /api/follow-ups/{id}` | Postmortem, `/follow-ups` | Built |
| UC-26 | Write runbooks | Engineer | FR-25 | `POST /api/services/{id}/runbooks`, `PUT`, `DELETE /api/runbooks/{id}` | `/runbooks` | Built |
| UC-27 | Manage members and roles | Admin | FR-01.6 | `GET`, `POST /api/users`, `PUT /api/users/{id}/role`, `PUT /api/users/{id}/enabled` | `/users` | Built |
| UC-28 | Manage services, SLA targets and dependencies | Admin | FR-14 | `POST`, `PUT /api/services`, `PUT /api/services/{id}/dependencies` | `/services` | Built |
| UC-29 | Manage on-call schedules | Admin | FR-15.1 | `PUT /api/services/{id}/on-call` | `/schedules` | Built; no rotations (FR-15.3) |
| UC-30 | Manage escalation policies | Admin | FR-07.3 | `PUT /api/services/{id}/escalation-policy` | `/escalation` | Built |
| UC-31 | Register monitoring tools | Admin | FR-03.1, D31 | `GET`, `POST /api/tools`, `DELETE /api/tools/{id}` | `/tools` | Built |
| UC-32 | Manage monitors and heartbeats | Admin | FR-22 | `POST`, `PUT /api/monitors`, `POST`, `PUT /api/heartbeats` | `/monitors`, `/heartbeats` | Built |
| UC-33 | Choose services on the status page | Admin | FR-21 | `PATCH /api/services/{id}/status-page` | `/status-pages` | Built |
| UC-34 | Connect the org's Grafana | Admin | D49 | `GET`, `PUT`, `DELETE /api/settings/telemetry`, `POST /api/settings/telemetry/test` | `/integrations` | Built |
| UC-35 | Read the audit log | Admin | FR-13 | `GET /api/audit` | `/audit` | Built |
| UC-36 | Send an alert | Monitoring tool | FR-03 | `POST /webhooks/alerts`, `POST /webhooks/grafana` | | Built |
| UC-37 | Report a deploy | Deploy pipeline | FR-20.1 | `POST /webhooks/deploys` | | Built |
| UC-38 | Ping a heartbeat | Scheduled job | FR-22 | `GET` or `POST /api/public/heartbeats/ping/{token}` | | Built |
| UC-39 | Escalate an unacknowledged incident | Scheduler | FR-07.3 to FR-07.7 | `EscalationWorker` | | Built |
| UC-40 | Check monitors and heartbeat deadlines | Scheduler | FR-22.1, FR-22.2 | `MonitorWorker`, `HeartbeatWorker` | | Built |
| UC-41 | Email a notification | Scheduler | FR-07.2 | `OutboxRelay`, `EmailWorker`, Resend | | Built, for orgs in `MAIL_ALLOWED_ORGS` |
| UC-42 | Read, comment and acknowledge from an AI assistant | AI assistant | FR-28 | `ai-service/mcp_server.py` (8 read tools, `add_comment`, `acknowledge`) | | Built |

## 4. Main use cases in full

### UC-12 Declare an incident

| | |
| --- | --- |
| Primary actor | Engineer (or Admin) |
| Includes | UC-13 Copy SLA targets and assign on-call. Extended by UC-14 (the triage hint suggests a severity) |
| Preconditions | Signed in; the org has the service, and the service has an SLA target for each severity |
| Postconditions | An OPEN incident with its number, reporter and creation time; both SLA clocks running; the assignee notified; the escalation task waiting if the service has a policy |

**Main flow**
1. The Engineer opens Declare incident, picks the service and severity, and enters a title and description. The form shows the service's targets for that severity and warns about a similar open incident (`duplicate-check`).
2. The backend checks the service and copies its response and resolution targets for the severity onto the incident. They never change afterwards, even if the severity or the service's targets change.
3. It takes the org's next incident number, and asks `OnCallService` for the person on call at that moment, or the service's fallback contact.
4. It saves the incident (OPEN) and an INCIDENT_CREATED timeline entry. If someone was found, it records ASSIGNED and sends them a PAGE notification, which also queues its email.
5. It writes the audit entry and, if the service has an escalation policy with steps, copies the steps into an escalation task.
6. It answers 201 with the incident; after the commit, every open page in the org refreshes.

**Alternatives**
- 2a. Missing or unknown service, or no target for the severity: 400 with the error under the field; nothing is saved.
- 3a. Nobody on call and no fallback contact: the incident is saved without an assignee.
- Any failure rolls the whole creation back, notification included.

**Tests** `IncidentControllerTest`, `IncidentCreationRollbackTest`, `OnCallServiceTest`, `IncidentsPage.test.tsx`.

### UC-36 Send an alert

| | |
| --- | --- |
| Primary actor | Monitoring tool |
| Includes | UC-13, when the alert opens a new incident |
| Preconditions | An Admin registered the tool (UC-31) and gave it its token |
| Postconditions | The alert is stored once, and is attached to an open incident or has opened one |

**Main flow**
1. The tool posts the alert to `/webhooks/alerts` (or a native Grafana payload to `/webhooks/grafana`) with its token.
2. The backend checks the token and the tool's rate limit, then finds the service by name, locking its row so two alerts for one service are handled one after the other.
3. It looks for the same event (same org, `source` and `event_id`). If there is none, it looks for an incident on the same service, from the same source, with the same non-blank correlation key, that is not RESOLVED or CLOSED.
4. If one exists, the alert is ATTACHED to it, with a timeline entry; otherwise the alert opens a new incident as in UC-12 (status NEW).
5. It answers 202 Accepted.

**Alternatives**
- 2a. Missing or revoked token: 401. Over the rate limit: 429 with `Retry-After`. Unknown service: 400.
- 3a. The same event with the same payload again: counted once, nothing new, 202.
- 3b. The same event with a different payload: 409, nothing changes.
- 4a. Two copies of a new event arrive at once: the unique key on (`org_id`, `source`, `event_id`) lets one in; the other gets 409.

**Tests** `AlertWebhookTest`, `AlertIntakeServiceTest`, `AlertGroupingTest`, `GrafanaWebhookTest`, `AlertWebhookOrgTest`.

### UC-15 Acknowledge

| | |
| --- | --- |
| Primary actor | Engineer (or Admin; an AI assistant through UC-42) |
| Preconditions | The incident is OPEN; the caller sends the version of the incident they saw |
| Postconditions | ACKNOWLEDGED; the caller is the assignee (Lead); the response clock stopped, the resolution clock still running; escalation cancelled |

**Main flow**
1. The Engineer presses Acknowledge; the request carries `expectedVersion`.
2. The backend checks the version is still current and the incident is OPEN.
3. The caller becomes the Lead, `acknowledgedAt` is set, the escalation task is cancelled, and an ACKNOWLEDGED timeline entry is written.
4. It answers 200 with the new version.

**Alternatives**
- 2a. Someone else acknowledged first, or an escalation step changed the incident meanwhile: the version no longer matches, 409 "reload and try again"; nothing changes. Exactly one of two simultaneous acknowledgements wins.
- 2b. A Viewer: 403.

**Tests** `AcknowledgeTest`, `AcknowledgeRaceTest`, `EscalationIntegrationTest`.

### UC-16 Change status (with UC-17)

| | |
| --- | --- |
| Primary actor | Engineer (or Admin) |
| Extended by | UC-17, when closing an incident whose highest severity was SEV1 or SEV2 |
| Preconditions | The incident was acknowledged; the caller sends the version they saw |
| Postconditions | The new status and a timeline entry with who and when; at RESOLVED the resolution clock stops |

**Main flow**
1. The Engineer picks the next status; the page offers only the legal ones: ACKNOWLEDGED → INVESTIGATING → IDENTIFIED → MONITORING → RESOLVED → CLOSED, plus INVESTIGATING → MONITORING and back.
2. The backend checks the version and asks `TransitionPolicy.isLegal(from, to)`.
3. To RESOLVED: a recovery note is required; `resolvedAt` is set.
4. To CLOSED: if the incident ever was SEV1 or SEV2, `requireReviewedForClosure` checks that its postmortem is REVIEWED (UC-17).
5. It saves the status and the timeline entry and answers 200.

**Alternatives**
- 2a. Any other transition (OPEN → INVESTIGATING included: OPEN changes only through UC-15): 409, nothing changes.
- 2b. Stale version: 409.
- 3a. Blank recovery note: 400 on `note`.
- 4a. No reviewed postmortem for a SEV1 or SEV2: 409 "A reviewed postmortem is required".

**Tests** `TransitionPolicyTest` (all 49 status pairs), `TransitionPolicyPropertyTest`, `IncidentStatusTest`, `IncidentControllerTransitionTest`, `PostmortemTest`.

### UC-39 Escalate an unacknowledged incident

| | |
| --- | --- |
| Primary actor | Scheduler (`EscalationWorker`) |
| Preconditions | The incident is OPEN and has an escalation task whose next step is due |
| Postconditions | The step's contact was notified once; the incident's assignee is unchanged |

**Main flow**
1. The worker finds tasks whose `nextDueAt` has passed. Deadlines are stored in the database, so a restart neither loses nor repeats a step.
2. In its own transaction, it checks again that the incident is still OPEN.
3. It sends the step's contact a PAGE notification and writes an ESCALATED timeline entry. It raises the incident's version, so an acknowledgement based on the older version loses cleanly.
4. It moves the task to the next step and sets its deadline.

**Alternatives**
- 2a. The incident was acknowledged meanwhile: the task is CANCELLED; nothing is sent.
- 4a. No steps left: the fallback contact is notified once (or the timeline says none is configured) and the task is EXHAUSTED. The incident stays OPEN: escalation never acknowledges, resolves or reassigns.

**Tests** `EscalationIntegrationTest`, `EscalationServiceTest`, `EscalationWorkerTest`, `EscalationWorkerOrgTest`.

### UC-21 Investigate with AI and accept or reject actions

| | |
| --- | --- |
| Primary actor | Engineer (or Admin) |
| Secondary actor | AI service |
| Preconditions | The AI service is configured (`AI_SERVICE_URL`) |
| Postconditions | A saved investigation: a summary, hypotheses that cite real evidence, and suggested actions, each awaiting a person's decision. Nothing about the incident changes |

**Main flow**
1. The Engineer presses Investigate on the incident page.
2. The backend reads the incident, its timeline and its service's deploys, then (outside any transaction) the service's logs and metrics from one hour before the incident, up to 24 hours.
3. It sends this evidence to the AI service, whose agent loop works only from it, within a step, time and token limit.
4. It keeps only hypotheses whose cited evidence exists, saves the investigation with a timeline entry, and answers 201.
5. Later, a person accepts or rejects each suggested action. The decision is recorded with who and when, and a timeline entry; the action itself is never carried out by Settle.

**Alternatives**
- 2a. Grafana not connected or unavailable: that evidence is empty; the investigation still runs.
- 3a. AI service down, slow, or returning something unusable: 503; the rest of the page works.
- 5a. The action was already decided: 409. Unknown investigation or action: 404.

**Tests** `InvestigationIntegrationTest`, `InvestigationServiceTest`, `InvestigationTransactionTest`, `AiInvestigationClientTest`, `IncidentAIPanel.test.tsx`.

## 5. Workflows and user stories

Himanshu's review (1 December 2026) grouped the stories into 13 workflows. Each one below lists the use
cases above that make it up and its status against the code. Every formal story falls in one workflow.

| Workflow | Use cases | User stories | Status |
| --- | --- | --- | --- |
| W1 Create an organization and manage access | UC-01, UC-02, UC-05, UC-27 | US-31, US-01, US-25 | Built |
| W2 Configure a service and its on-call cover | UC-13, UC-28, UC-29, UC-30 | US-05, US-06 | Built. With no shift and no fallback, the incident is created with no assignee |
| W3 Receive and group a monitoring alert | UC-31, UC-36 | US-02, US-04 | Built |
| W4 Declare an incident by hand | UC-12, UC-13, UC-14 | US-03 | Built |
| W5 Acknowledge or escalate an incident | UC-15, UC-39 | US-07, US-08, US-12 | Built |
| W6 Coordinate the response | UC-16, UC-18, UC-19, UC-20 | US-09, US-10, US-11 | Built |
| W7 Resolve, review and close | UC-16, UC-17, UC-24, UC-25 | US-13, US-14 | Built |
| W8 Review history, insights and the audit log | UC-07, UC-10, UC-35 | US-15, US-16, US-17 | Built in part: no date-range or team filter (FR-12.2) |
| W9 Investigate with AI | UC-21, UC-22, UC-42 | US-18, US-30 | Built; the AI service runs locally, not on the deployed app (D37) |
| W10 Link a deploy to an incident | UC-20, UC-37 | US-19 | Built in part: no DORA reports (FR-20.2) |
| W11 Publish a customer update | UC-03, UC-23, UC-33 | US-20 | Built |
| W12 Check dependencies and runbooks | UC-08, UC-26 | US-26, US-27 | Built |
| W13 Read a service's logs and metrics | UC-09, UC-34 | US-28, US-29 | Built |
