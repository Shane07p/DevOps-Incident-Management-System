# Sprint 2

**Goal:** Alerts come in from monitoring tools, are deduplicated and grouped into incidents, and reach the on-call person.

| | |
| --- | --- |
| Planned | Issues posted 17 October; planned to end Thursday 22 October |
| Actual | Last Sprint 2 issue closed 13 November |
| Stories | US-02 Receive alerts, US-04 On-call, US-06 Notifications |
| Issues | 17 of 17 done |
| Pull requests | 18 merged, +13,610 / −193 lines |
| Contributors (pull requests) | Shane (3), Shlok (3), Manush (2), Het (2), Himanshu (2), Dhruva (2), Bhakti (1), Utsav B (1), Utsav D (1), Manan (1) |

## What was built

- **Alert intake:** monitoring tools with tokens, the alert webhook, and rate limits on login and the webhook.
- **Deduplication and grouping:** alerts group only by an explicit source and service correlation key; uniqueness on `(source, event_id)` is the final duplicate guard.
- **On-call:** schedules with shifts, a fallback contact, and assignment of a new incident to whoever is on call.
- **Notifications:** in-app notifications and the notification bell.
- **Monitoring:** uptime monitors from one region and heartbeats, with their pages.
- **Screens:** Tools, On-call and the Alert inbox.
- **AI and demo groundwork:** Ollama with an embedding model in ai-service, a labelled set of public postmortems, demo-shop v1 with local structured logs and metrics export to Grafana Cloud, the Grafana Cloud account, and the demo-shop scenario table.

## Class diagrams

Two views of the domain model.

**The model at the end of Sprint 2.** Every entity as it stood when the sprint ended, traced to the sprint's pull requests: green classes are new in this sprint, amber ones changed (with the added members marked), grey ones are unchanged. The panel at the bottom lists what the sprint added and the PR for each change. [Full size (PDF)](../../2-design/diagrams/class/sprint-models/sprint-2-model.pdf).

![Domain model at the end of Sprint 2](../../2-design/diagrams/class/sprint-models/sprint-2-model.png)

**The classes Sprint 2 added, as they are in the code now.** Only this sprint's entities, with their associations to earlier classes (grey). Drawn from the JPA entities at submission, so a class also shows members later sprints added. Source: [sprint-class-diagrams.puml](../../2-design/diagrams/class/sprint-class-diagrams.puml); the whole model is [class-diagram.drawio](../../2-design/diagrams/class/class-diagram.drawio).

![Classes added in Sprint 2](../../2-design/diagrams/class/sprint-2-classes.svg)

## Sequence diagram

**An alert opens or joins an incident (FR-03.1 to FR-03.4).** Source: `ToolTokenInterceptor`, `AlertService.processAlert`. Alerts group only by an explicit correlation key;
the unique `(source, event_id)` pair is the last guard against duplicates.

```mermaid
sequenceDiagram
  autonumber
  participant Tool as Monitoring tool
  participant I as ToolTokenInterceptor
  participant In as AlertIntakeService
  participant TS as ToolService
  participant RL as RateLimitService
  participant C as AlertWebhookController
  participant AS as AlertService
  participant SR as ServiceRepository
  participant D as AlertDeduplicationService
  participant K as AlertCorrelationService
  participant IS as IncidentService
  participant AR as AlertRepository
  participant T as TimelineEntryRepository
  Tool->>I: POST /webhooks/alerts (Bearer tool token)
  I->>In: authenticate(Authorization header)
  In->>TS: validateToken(token)
  break missing, wrong, or revoked token
    I-->>Tool: 401
  end
  I->>RL: checkWebhook(toolId)
  break over the tool's limit
    I-->>Tool: 429
  end
  Note over I: OrgContext set to the tool's org
  I->>C: request continues
  C->>In: processAlert(tool, request)
  In->>AS: processAlert(tool, request)
  AS->>SR: Look up service by name with a row lock
  break service is unknown
    C-->>Tool: 400, service field error
  end
  AS->>D: findExisting(source, eventId, fingerprint), row lock
  alt same event, same payload
    D-->>AS: the saved alert (counted once, nothing new)
    C-->>Tool: 202 Accepted
  else same event, changed payload
    C-->>Tool: 409, transaction rolls back
  else new event
    AS->>K: findMatchingIncident(serviceId, source, correlationKey)
    alt same service, source and non-blank key on an incident not RESOLVED or CLOSED
      K-->>AS: that incident, locked (alert ATTACHED)
    else none
      AS->>IS: createIncidentFromAlert(request, source, key)
      IS-->>AS: new incident, as in Sprint 1 (alert NEW)
    end
    AS->>AR: saveAndFlush(alert), unique (source, event_id)
    alt concurrent insert violates uniqueness
      C-->>Tool: 409, transaction rolls back
    else saved
      AS->>T: save(ALERT_ATTACHED)
      C-->>Tool: 202 Accepted
    end
  end
```

The same diagram in UML notation is page *SD-S2* of [sequence-diagrams.drawio](../../2-design/diagrams/sequence/sequence-diagrams.drawio) (open it in draw.io).

## Issues and pull requests

Owner is the issue's assignee. Each pull request names its author and merge date (2026). "Also committed"
names anyone else who wrote at least 20% of the lines changed in that issue's own commits, usually
review fixes pushed to the branch. Checked against GitHub on 1 December 2026.

| Issue | Work | Owner | Pull requests | Also committed | State |
| --- | --- | --- | --- | --- | --- |
| [#62](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/62) | Run Ollama with an embedding model in ai-service | Himanshu | [#99](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/99) (Himanshu, 10/22) | – | Done |
| [#63](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/63) | Collect and label public postmortems | Bhakti | [#110](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/110) (Bhakti, 10/21) | – | Done |
| [#64](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/64) | Demo-shop scenario table | Dhruva | [#204](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/204) (Dhruva, 11/06) | – | Done |
| [#68](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/68) | Tool tokens and the alert webhook | Het | [#115](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/115) (Het, 10/26) | – | Done |
| [#69](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/69) | Rate limits on login and the alert webhook | Het | [#126](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/126) (Het, 10/29) | Shane | Done |
| [#70](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/70) | In-app notifications | Utsav D | [#148](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/148) (Utsav D, 10/31) | Shane | Done |
| [#71](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/71) | On-call schedules and assignment at creation | Utsav B | [#112](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/112) (Utsav B, 10/26) | – | Done |
| [#72](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/72) | Alert deduplication and grouping | Manan | [#123](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/123) (Manan, 10/29) | Shane | Done |
| [#73](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/73) | Uptime monitors from one region | Manush | [#174](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/174) (Manush, 11/05) | Shane | Done |
| [#74](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/74) | Heartbeats | Dhruva | [#235](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/235) (Dhruva, 11/12) | – | Done |
| [#75](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/75) | Grafana Cloud account and its settings | Shane | [#178](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/178) (Shane, 11/02) | – | Done |
| [#76](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/76) | Demo shop v1 | Himanshu | [#111](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/111) (Himanshu, 10/26) | – | Done |
| [#77](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/77) | Tools page | Shane | [#138](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/138) (Shane, 10/29) | – | Done |
| [#78](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/78) | Notification bell | Shane | [#176](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/176) (Shane, 11/02) | – | Done |
| [#79](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/79) | Monitors and heartbeats pages | Manush | [#270](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/270) (Manush, 11/13) | Shane | Done |
| [#80](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/80) | On-call page | Shlok | [#124](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/124) (Shlok, 10/28) | – | Done |
| [#81](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/81) | Alert inbox page | Shlok | [#125](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/125) (Shlok, 10/28), [#201](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/201) (Shlok, 11/03) | – | Done |

## Verification

51 test cases are listed for this sprint in [test-cases.md](../../4-testing/test-cases.md#sprint-2) (51 automated), under 6 topics: Rate limits, Tools and alert intake, Deduplication and grouping, On-call, Notifications, Monitors and heartbeats. The current automated-suite run is recorded in the [testing summary](../../4-testing/testing-summary.md#1-at-a-glance).

## What slipped

Planned for one week. Most issues closed between 21 October and 6 November; heartbeats (12 November) and the monitors and heartbeats pages (13 November) came last.
