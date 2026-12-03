# Sprint 6

**Goal:** Harden for the demo: end-to-end, performance and accessibility testing, AI evaluation, free-tier readiness, and the redesign.

| | |
| --- | --- |
| Planned | Issues posted 12 to 15 November (#57 moved here from Sprint 1); plan: end with Sprint 5 on 16 November |
| Actual | All issues but #254 closed by 21 November; #254 closed 3 December |
| Stories | None new: quality and readiness work |
| Issues | 10 of 11 done |
| Pull requests | 11 merged, +40,501 / −5,345 lines |
| Contributors (pull requests) | Shane (3), Shlok (3), Utsav B (2), Manan (1), Dhruva (1), Het (1) |

## What was built

- **End to end:** the Cypress test of one complete incident flow, run in CI on every pull request.
- **Performance:** k6 checks of NFR-01 locally and on the deployed app.
- **Accessibility:** an axe and keyboard pass, and contrast fixes to meet WCAG AA.
- **AI evaluation runs:** AI-2, AI-3 and AI-4 against labelled data.
- **Free-tier readiness:** the demo warm-up script and the demo-day checklist.
- **Each organization's own Grafana (D49):** connected from the Integrations page, with its token encrypted.
- **Redesign:** the design foundation, the overview and incident pages, landing and sign-in, the configuration pages, and the admin pages.

## Class diagrams

Two views of the domain model.

**The model at the end of Sprint 6.** Every entity as it stood when the sprint ended, traced to the sprint's pull requests: green classes are new in this sprint, amber ones changed (with the added members marked), grey ones are unchanged. The panel at the bottom lists what the sprint added and the PR for each change. [Full size (PDF)](../../2-design/diagrams/class/sprint-models/sprint-6-model.pdf).

![Domain model at the end of Sprint 6](../../2-design/diagrams/class/sprint-models/sprint-6-model.png)

**The classes Sprint 6 added, as they are in the code now.** Only this sprint's entities, with their associations to earlier classes (grey). Drawn from the JPA entities at submission, so a class also shows members later sprints added. Source: [sprint-class-diagrams.puml](../../2-design/diagrams/class/sprint-class-diagrams.puml); the whole model is [class-diagram.drawio](../../2-design/diagrams/class/class-diagram.drawio).

![Classes added in Sprint 6](../../2-design/diagrams/class/sprint-6-classes.svg)

## Sequence diagram

**An organization connects its own Grafana (D49).** Source: `TelemetryConnectionService.save` and `test`. Only public HTTPS addresses are accepted, and the token
is stored encrypted per org; it is never returned.

```mermaid
sequenceDiagram
  autonumber
  actor A as Admin
  participant UI as Integrations page
  participant C as TelemetryConnectionController
  participant S as TelemetryConnectionService
  participant H as TelemetryHttp
  participant Ci as TokenCipher
  participant R as TelemetryConnectionRepository
  participant Au as AuditService
  participant G as Grafana Cloud
  A->>UI: one or both store URLs, optional users and label names, read-only token
  UI->>C: PUT /api/settings/telemetry (expectedVersion on an edit)
  C->>S: save(request, actorId)
  S->>R: findFirstByOrderByIdAsc(), scoped to the org
  break existing connection without expectedVersion
    C-->>UI: 400, version field error
  end
  break submitted version no longer matches the connection
    C-->>UI: 409 Conflict
    UI->>C: GET /api/settings/telemetry to reload
  end
  S->>H: check each supplied URL
  break neither URL provided or an invalid URL
    C-->>UI: 400, field error
  end
  opt replacement token provided
    S->>Ci: encrypt(orgId, token)
    Ci-->>S: ciphertext
  end
  break new connection without a token
    C-->>UI: 400, token required
  end
  S->>R: create or change, then saveAndFlush(connection)
  break another save won the race
    C-->>UI: 409 Conflict
    UI->>C: GET /api/settings/telemetry to reload
  end
  S->>Au: record(TELEMETRY_CONNECTED)
  C-->>UI: 200, connection and version without the token
  A->>UI: Test connection
  UI->>C: POST /api/settings/telemetry/test
  C->>S: test()
  S->>R: load the saved connection for the org
  alt no configuration saved
    C-->>UI: 503, Grafana not connected
  else configuration exists
    S->>H: recheck each configured URL
    S->>Ci: decrypt(orgId, ciphertext)
    S->>H: probe allowed stores with the org's token
    H->>G: HTTPS with guarded DNS: Prometheus /api/v1/query (vector(1)), Loki /loki/api/v1/labels
    G-->>H: answer or error
    C-->>UI: 200, each store's result or reason
  end
```

The same diagram in UML notation is page *SD-S6* of [sequence-diagrams.drawio](../../2-design/diagrams/sequence/sequence-diagrams.drawio) (open it in draw.io).

## Issues and pull requests

Owner is the issue's assignee. Each pull request names its author and merge date (2026). "Also committed"
names anyone else who wrote at least 20% of the lines changed in that issue's own commits, usually
review fixes pushed to the branch. Checked against GitHub on 1 December 2026.

| Issue | Work | Owner | Pull requests | Also committed | State |
| --- | --- | --- | --- | --- | --- |
| [#57](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/57) | Cypress test of one complete incident flow | Utsav B | [#288](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/288) (Utsav B, 11/20) | – | Done |
| [#250](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/250) | Performance check with k6 | Het | [#287](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/287) (Het, 11/18) | – | Done |
| [#251](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/251) | Accessibility pass | Manan | [#294](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/294) (Manan, 11/20) | Shane | Done |
| [#252](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/252) | AI evaluation runs | Dhruva | [#285](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/285) (Dhruva, 11/20) | – | Done |
| [#253](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/253) | Free-tier readiness for the demo | Utsav B | [#289](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/289) (Utsav B, 11/20) | Shane | Done |
| [#254](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/254) | Demo script and demo data | Shane | #317 (Shane) | – | Done |
| [#260](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/260) | Each organization connects its own Grafana | Shane | [#261](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/261) (Shane, 11/12) | – | Done |
| [#265](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/265) | Redesign foundation: tokens, fonts, theme, app shell, shared components | Shlok | [#274](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/274) (Shlok, 11/13) | – | Done |
| [#266](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/266) | Redesign: overview and incident pages | Shlok | [#276](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/276) (Shlok, 11/13) | – | Done |
| [#267](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/267) | Redesign: landing, sign-in, services, runbooks, schedules, escalation, alerts | Shane | [#277](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/277) (Shane, 11/13), [#280](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/280) (Shane, 11/15), [#299](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/299) (Shlok, 11/21) | – | Done |
| [#286](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/286) | Redesign: members, tools, audit log, integrations, access tokens, logs, status page | Shlok | [#299](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/299) (Shlok, 11/21) | – | Done |

## Verification

Recorded in the [test report](../../4-testing/test-report.md): the Cypress incident flow passed (TC-E2E-57a to e, 20 November, `07a877c`) and runs in CI on every pull request; k6 met NFR-01 locally (board p95 52.89 ms, alert intake p95 37.88 ms at 10 alerts/s) and, on the deployed free tier, the board and detail met it while alert intake (p95 3.12 s) did not; the Edge axe audit found 0 contrast violations on 5 pages in both themes; the AI evaluation scored AI-4 triage at 11 of 25. The cases are in [test-cases.md](../../4-testing/test-cases.md): Cypress incident flow, Demo warm-up readiness, Performance and latency, Accessibility pass.

## What slipped

#254 (demo script and demo data) closed late, on 3 December: the script is [demo-script.md](../../demo-script.md), and the demo data was set up by hand in the deployed org.
