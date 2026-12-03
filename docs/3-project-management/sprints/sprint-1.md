# Sprint 1

**Goal:** A logged-in user can register a service and create an incident.

| | |
| --- | --- |
| Planned | Started 8 October 2026; planned to end Monday 19 October |
| Actual | Last Sprint 1 pull request merged Monday 26 October (7 days late) |
| Stories | US-01 Users and roles, US-05 Register a service, US-03 Create an incident |
| Issues | 12 of 13 done, 1 closed as not planned |
| Pull requests | 10 merged, +14,721 / −1,016 lines |
| Contributors (pull requests) | Shane (4), Utsav B (2), Shlok (2), Het (1), Manan (1) |

## What was built

- **Foundations** (before the milestone issues): the Spring Boot backend with its own `incident` schema, Flyway migrations and an opt-in dev seed, JWT login, the backend's feature-and-layer folders with Lombok, the FastAPI AI-service skeleton, shared UI components, and the API client with Zod response schemas.
- **Users and roles:** the user administration API (Admin, Engineer, Viewer) and the Users page; `SecurityMatrixTest`, which calls every endpoint as every role.
- **Service catalog:** the services API with criticality, owner and per-severity SLA targets, and the Services page with its SLA grid.
- **Incidents:** create, list and detail through the API, with the incident list, detail page and create form.
- **Audit:** the append-only audit writer (`AuditService`).
- **Running it:** the Compose web service with nginx, and HikariCP pool settings.

## Class diagrams

Two views of the domain model.

**The model at the end of Sprint 1.** Every entity as it stood when the sprint ended, traced to the sprint's pull requests: green classes are new in this sprint, amber ones changed (with the added members marked), grey ones are unchanged. The panel at the bottom lists what the sprint added and the PR for each change. [Full size (PDF)](../../2-design/diagrams/class/sprint-models/sprint-1-model.pdf).

![Domain model at the end of Sprint 1](../../2-design/diagrams/class/sprint-models/sprint-1-model.png)

**The classes Sprint 1 added, as they are in the code now.** Only this sprint's entities, with their associations to earlier classes (grey). Drawn from the JPA entities at submission, so a class also shows members later sprints added. Source: [sprint-class-diagrams.puml](../../2-design/diagrams/class/sprint-class-diagrams.puml); the whole model is [class-diagram.drawio](../../2-design/diagrams/class/class-diagram.drawio).

![Classes added in Sprint 1](../../2-design/diagrams/class/sprint-1-classes.svg)

## Sequence diagram

**Declare an incident (FR-02, FR-05.1, FR-16).** Source: `IncidentService.createIncident`. The SLA targets are copied into the incident when it is created
and never change; both clocks start at that moment.

```mermaid
sequenceDiagram
  autonumber
  actor E as Engineer
  participant UI as Declare form
  participant C as IncidentController
  participant S as IncidentService
  participant Cat as ServiceCatalogService
  participant Org as OrganizationRepository
  participant OC as OnCallService
  participant R as IncidentRepository
  participant T as TimelineEntryRepository
  participant N as NotificationService
  participant A as AuditService
  participant Esc as EscalationService
  E->>UI: title, description, service, severity
  UI->>C: POST /api/incidents (JWT)
  C->>S: createIncident(request, reporterId)
  S->>Cat: requireForIncident(serviceId)
  alt service missing or unknown, or no SLA target for this severity
    S-->>C: FieldValidationException
    C-->>UI: 400, error on serviceId or severity
  else service has the target
    Cat-->>S: service with its SLA targets
    Note over S: copy responseMinutes and resolutionMinutes,<br/>both clocks start now (status OPEN)
    S->>Org: findLockedById(org), takeIncidentNumber()
    S->>OC: resolveAssignee(service, now)
    OC-->>S: on-call person, fallback contact, or nobody
    S->>R: save(incident)
    S->>T: save(INCIDENT_CREATED)
    opt on-call or fallback assignee found
      S->>T: save(ASSIGNED)
      S->>N: createNotification(assignee, PAGE)
      Note over N: Save Notification and NOTIFICATION_CREATED outbox row together
    end
    S->>A: record(INCIDENT_CREATED)
    S->>Esc: createTaskForIncident(incident, now)
    Note over Esc: Copy escalation steps only if the service has a policy with steps
    S-->>C: IncidentResponse
    C-->>UI: 201 Created
    Note over S,N: After commit, SSE tells the org the incident changed. OutboxRelay later publishes to RabbitMQ and EmailWorker applies the email policy.
  end
```

The same diagram in UML notation is page *SD-S1* of [sequence-diagrams.drawio](../../2-design/diagrams/sequence/sequence-diagrams.drawio) (open it in draw.io).

## Issues and pull requests

Owner is the issue's assignee. Each pull request names its author and merge date (2026). "Also committed"
names anyone else who wrote at least 20% of the lines changed in that issue's own commits, usually
review fixes pushed to the branch. Checked against GitHub on 1 December 2026.

| Issue | Work | Owner | Pull requests | Also committed | State |
| --- | --- | --- | --- | --- | --- |
| [#42](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/42) | API client: fix ENGINEER role, handle 401 and 204, add tests | Bhakti | [#61](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/61) (Shane, 10/17) | – | Done |
| [#47](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/47) | Audit writer (AuditService) | Utsav B | [#100](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/100) (Utsav B, 10/19) | – | Done |
| [#48](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/48) | User administration API | Het | [#109](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/109) (Het, 10/20) | – | Done |
| [#49](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/49) | Service catalog API | Utsav B | [#102](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/102) (Utsav B, 10/26) | – | Done |
| [#50](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/50) | Incidents API: create, list, detail | Manan, Utsav D | [#103](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/103) (Manan, 10/26) | – | Done |
| [#51](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/51) | Frontend foundation: theme, app shell, routing, auth | Unassigned | [#61](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/61) (Shane, 10/17) | – | Done |
| [#52](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/52) | Login page | Unassigned | [#61](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/61) (Shane, 10/17) | – | Done |
| [#53](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/53) | Users page | Shane | [#105](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/105) (Shane, 10/19) | – | Done |
| [#54](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/54) | Services list and form with the SLA grid | Shlok | [#107](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/107) (Shlok, 10/21) | – | Done |
| [#55](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/55) | Incident list, detail page, and create-incident form | Shlok | [#108](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/108) (Shlok, 10/21) | – | Done |
| [#56](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/56) | SecurityMatrixTest: every endpoint × every role | Unassigned | Folded into #48; the test landed in #109 | – | Closed, not planned |
| [#58](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/58) | Manual demo run, traceability, and the Sprint 1 record | Shane | [#120](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/120) (Shane, 10/26) | – | Done |
| [#59](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/59) | Compose web service with nginx, and HikariCP settings | Shane | [#106](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/106) (Shane, 10/19) | – | Done |

## Verification

83 test cases were designed for this sprint in [test-cases.md](../../4-testing/test-cases.md#sprint-1) (83 automated cases, including the database check for an unknown criticality), under 9 topics: Login and sessions, Permissions, User administration, Service catalog, Service dependencies and blast radius, Incidents, SLA clocks, Property-based checks, Append-only records. The current automated-suite run is recorded in the [testing summary](../../4-testing/testing-summary.md#1-at-a-glance).

CI on `main` at `b3d7e64`: backend 231 tests, frontend 43, AI service 35, demo shop 35, all passing; backend line coverage 94.97%. The 10-step demo passed in Chrome 155 and Firefox 153 (details in the [test report](../../4-testing/test-report.md#sprint-1-planned-to-end-monday-19-october-its-last-pr-merged-monday-26-october)).

## What slipped

No API test yet for TC-FR-14.1c, e, f at the time. Frontend coverage fell from 62% to 46%, recovered in later sprints. The Cypress demo test (#57) moved to Sprint 6.
