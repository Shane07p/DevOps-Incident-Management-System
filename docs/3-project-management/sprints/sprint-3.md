# Sprint 3

**Goal:** Engineers respond to an incident from start to finish, and unacknowledged incidents escalate.

| | |
| --- | --- |
| Planned | Issues posted 17 October; planned to end Sunday 25 October |
| Actual | Last Sprint 3 issue closed 13 November |
| Stories | US-07 to US-11: acknowledge, change status and severity, reassign and incident roles, escalate, comment and correct |
| Issues | 15 of 15 done |
| Pull requests | 19 merged, +18,791 / −1,373 lines |
| Contributors (pull requests) | Shane (5), Dhruva (4), Utsav B (3), Shlok (2), Bhakti (1), Manan (1), Het (1), Himanshu (1), Utsav D (1) |

## What was built

- **Response:** acknowledge (the first accepted acknowledger becomes the assignee), status changes along the legal lifecycle only, severity changes with a reason, reassignment and incident roles (Lead, Comms, Ops).
- **Escalation:** escalation policies with steps, the escalation worker, and the policies page; Sprint 3 introduced the transactional outbox and RabbitMQ relay. The current email worker consumes notification events from that relay.
- **Timeline:** comments and attributed corrections as append-only timeline entries; the incident actions and timeline on the incident page.
- **Monitoring:** checks from several regions in Grafana Cloud, and Grafana alerts into Settle's intake.
- **AI SRE groundwork:** the agent tool loop on demo data, log-pattern evidence, metric-baseline and deploy-window evidence, and recorded demo-shop telemetry for the five fault scenarios.
- **Accounts:** on-call schedule changes are audited; Admins disable and enable members.

## Class diagrams

Two views of the domain model.

**The model at the end of Sprint 3.** Every entity as it stood when the sprint ended, traced to the sprint's pull requests: green classes are new in this sprint, amber ones changed (with the added members marked), grey ones are unchanged. The panel at the bottom lists what the sprint added and the PR for each change. [Full size (PDF)](../../2-design/diagrams/class/sprint-models/sprint-3-model.pdf).

![Domain model at the end of Sprint 3](../../2-design/diagrams/class/sprint-models/sprint-3-model.png)

**The classes Sprint 3 added, as they are in the code now.** Only this sprint's entities, with their associations to earlier classes (grey). Drawn from the JPA entities at submission, so a class also shows members later sprints added. Source: [sprint-class-diagrams.puml](../../2-design/diagrams/class/sprint-class-diagrams.puml); the whole model is [class-diagram.drawio](../../2-design/diagrams/class/class-diagram.drawio).

![Classes added in Sprint 3](../../2-design/diagrams/class/sprint-3-classes.svg)

## Sequence diagram

**Two people acknowledge at once (FR-06, FR-07.4, FR-16.2).** Source: `IncidentService.acknowledgeIncident`. The first accepted acknowledger becomes Lead and the response
clock stops; the resolution clock keeps running. `@Version` on `Incident` makes the second request lose.

```mermaid
sequenceDiagram
  autonumber
  actor A as Engineer A
  actor B as Engineer B
  participant C as IncidentController
  participant S as IncidentService
  participant Inc as Incident
  participant R as IncidentRepository
  participant Esc as EscalationService
  participant T as TimelineEntryRepository
  participant H as ApiExceptionHandler
  par both saw version 3
    A->>C: POST /api/incidents/7/acknowledge {expectedVersion: 3}
  and
    B->>C: POST /api/incidents/7/acknowledge {expectedVersion: 3}
  end
  C->>S: acknowledgeIncident(7, 3, A)
  S->>S: requireVersion(3), status is OPEN
  S->>Inc: acknowledge(A, now)
  Note over Inc: status ACKNOWLEDGED, A becomes Lead, response clock stops.<br/>Resolution clock keeps running
  S->>R: saveAndFlush(incident), version becomes 4
  S->>Esc: cancelTaskForIncident(7, now)
  S->>T: save(ACKNOWLEDGED)
  C-->>A: 200, incident with Lead A
  C->>S: acknowledgeIncident(7, 3, B)
  alt B read the incident before A committed
    S->>R: saveAndFlush(incident)
    R-->>S: OptimisticLockingFailureException
  else B read it after A committed
    S-->>S: requireVersion(3) fails because the saved version is 4
  end
  S-->>H: the exception
  H-->>B: 409, reload and try again
```

The same diagram in UML notation is page *SD-S3* of [sequence-diagrams.drawio](../../2-design/diagrams/sequence/sequence-diagrams.drawio) (open it in draw.io).

## Issues and pull requests

Owner is the issue's assignee. Each pull request names its author and merge date (2026). "Also committed"
names anyone else who wrote at least 20% of the lines changed in that issue's own commits, usually
review fixes pushed to the branch. Checked against GitHub on 1 December 2026.

| Issue | Work | Owner | Pull requests | Also committed | State |
| --- | --- | --- | --- | --- | --- |
| [#82](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/82) | RabbitMQ hosting | Shane | [#177](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/177) (Shane, 11/02) | – | Done |
| [#83](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/83) | Acknowledge an incident | Utsav B | [#259](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/259) (Utsav B, 11/12) | – | Done |
| [#84](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/84) | Status and severity changes | Utsav B | [#272](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/272) (Utsav B, 11/13) | Shane | Done |
| [#85](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/85) | Escalation policies and the escalation worker | Utsav B | [#135](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/135) (Utsav B, 10/29) | – | Done |
| [#86](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/86) | Reassign and incident roles | Het | [#203](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/203) (Het, 11/04), [#218](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/218) (Shane, 11/07) | – | Done |
| [#87](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/87) | Comments and corrections | Manan | [#195](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/195) (Manan, 11/03) | – | Done |
| [#88](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/88) | Checks from several regions, and Grafana alerts into intake | Dhruva | [#256](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/256) (Dhruva, 11/13) | Shane | Done |
| [#89](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/89) | Incident actions and the timeline | Shlok | [#230](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/230) (Shlok, 11/10), [#231](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/231) (Shlok, 11/13) | – | Done |
| [#90](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/90) | Escalation policies page | Shane | [#144](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/144) (Shane, 10/29) | – | Done |
| [#91](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/91) | Agent tool loop on demo data | Himanshu | [#181](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/181) (Himanshu, 11/02) | – | Done |
| [#92](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/92) | Log-pattern evidence | Bhakti | [#122](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/122) (Bhakti, 10/28) | – | Done |
| [#93](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/93) | Metric-baseline and deploy-window evidence | Dhruva | [#224](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/224) (Dhruva, 11/10) | – | Done |
| [#142](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/142) | Recorded demo-shop telemetry for the five scenarios | Dhruva | [#214](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/214) (Dhruva, 11/08), [#215](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/215) (Dhruva, 11/08) | – | Done |
| [#146](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/146) | On-call schedule changes are not audited | Utsav D | [#207](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/207) (Utsav D, 11/04) | Shane | Done |
| [#147](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/147) | Disable and enable user accounts | Utsav D | [#237](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/237) (Shane, 11/11), [#238](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/238) (Shane, 11/11) | – | Done |

## Verification

72 test cases are listed for this sprint in [test-cases.md](../../4-testing/test-cases.md#sprint-3) (66 automated, 6 manual), under 11 topics: Incident lifecycle, Acknowledgement, Severity, Reassignment and roles, Comments and corrections, Escalation, Checks from several locations, Demo-shop scenario table, Recorded demo-shop telemetry for the five scenarios, AI SRE tool loop on demo data, Metric-baseline and deploy-window evidence. The current automated-suite run is recorded in the [testing summary](../../4-testing/testing-summary.md#1-at-a-glance).

## What slipped

Planned with Sprint 2 for the week of 19 to 25 October. Escalation, comments and log-pattern evidence landed by 3 November; acknowledgement and status changes, the core of the sprint, landed on 12 and 13 November.
