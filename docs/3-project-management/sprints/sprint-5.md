# Sprint 5

**Goal:** Close the loop after an incident (postmortems, follow-ups, insights) and add the AI features that act on a live incident.

| | |
| --- | --- |
| Planned | Issues posted 12 November; milestone due 16 November |
| Actual | Last Sprint 5 issue closed 20 November |
| Stories | US-13, US-14, US-16, US-18 |
| Issues | 11 of 11 done |
| Pull requests | 12 merged, +17,714 / −200 lines |
| Contributors (pull requests) | Shane (2), Dhruva (2), Het (2), Himanshu (2), Bhakti (2), Manan (1), Shlok (1) |

## What was built

- **Postmortems:** the postmortems API with the closure gate (a SEV1 or SEV2 incident closes only after its postmortem is reviewed, D17), and the postmortem editor.
- **Follow-ups:** the follow-ups API and their screens.
- **Insights:** the insights API and page (MTTA, MTTR, breaches, counts by severity and service).
- **Live updates:** changes pushed by the backend as server-sent events (D46).
- **AI-2 AI SRE:** an investigation in the app, with Accept and Reject on each suggested action; the AI never changes state itself.
- **AI-3 Drafting:** summaries, status updates and postmortem drafts, always editable and never auto-published.
- **AI-4 Triage hint:** a suggested severity and service on the declare form.
- **MCP write tools:** add a comment, acknowledge.
- **AI panel:** the incident page's AI panel that brings these together.

## Class diagrams

Two views of the domain model.

**The model at the end of Sprint 5.** Every entity as it stood when the sprint ended, traced to the sprint's pull requests: green classes are new in this sprint, amber ones changed (with the added members marked), grey ones are unchanged. The panel at the bottom lists what the sprint added and the PR for each change. [Full size (PDF)](../../2-design/diagrams/class/sprint-models/sprint-5-model.pdf).

![Domain model at the end of Sprint 5](../../2-design/diagrams/class/sprint-models/sprint-5-model.png)

**The classes Sprint 5 added, as they are in the code now.** Only this sprint's entities, with their associations to earlier classes (grey). Drawn from the JPA entities at submission, so a class also shows members later sprints added. Source: [sprint-class-diagrams.puml](../../2-design/diagrams/class/sprint-class-diagrams.puml); the whole model is [class-diagram.drawio](../../2-design/diagrams/class/class-diagram.drawio).

![Classes added in Sprint 5](../../2-design/diagrams/class/sprint-5-classes.svg)

## Sequence diagram

**AI SRE investigation, then Accept or Reject (FR-18, FR-19, AI-2).** Source: `InvestigationService.investigate` and `decideAction`. Evidence is read in a short transaction; no
transaction is open while ai-service works; the result is saved in a second transaction. The AI never changes
the incident: a person accepts or rejects each suggested action.

```mermaid
sequenceDiagram
  autonumber
  actor E as Engineer
  participant UI as AI panel
  participant C as InvestigationController
  participant S as InvestigationService
  participant DB as Repositories
  participant Tel as TelemetryService
  participant AI as AiInvestigationClient
  participant Svc as ai-service /investigate
  E->>UI: Investigate
  UI->>C: POST /api/incidents/7/investigations
  C->>S: investigate(7, actorId)
  rect rgb(235, 242, 250)
    Note over S,DB: transaction 1: snapshot
    S->>DB: incident, actor
    break incident or actor missing
      C-->>UI: 404 Not Found
    end
    break AI not set up on this server
      C-->>UI: 503 (page still works)
    end
    S->>DB: timeline entries, findForIncident(incident) deploys
  end
  Note over S: no transaction open from here
  S->>Tel: query logs and metrics from 1h before creation, up to 24h total
  Note over S,Tel: Unavailable telemetry contributes empty evidence
  S->>AI: investigate(request with the evidence bundle)
  AI->>Svc: POST /investigate
  break ai-service down, slow, or unusable answer
    AI-->>S: ServiceUnavailableException
    C-->>UI: 503 (page still works)
  end
  Svc->>Svc: agent loop calls evidence tools on the bundle
  Svc-->>AI: summary, hypotheses with cited evidence, suggested actions
  rect rgb(235, 242, 250)
    Note over S,DB: transaction 2: save
    S->>DB: Investigation, hypotheses whose evidence is real, actions, timeline entry
  end
  C-->>UI: 201 Created, investigation
  E->>UI: Accept or Reject an action
  UI->>C: POST /api/investigations/{id}/actions/{actionId}/decision
  C->>S: decideAction(investigationId, actionId, decision, actorId)
  S->>DB: find investigation, then actor
  break investigation or actor missing
    C-->>UI: 404 Not Found
  end
  S->>DB: recordDecision, only if undecided
  alt first decision
    S->>DB: save ACTION_ACCEPTED or ACTION_REJECTED timeline entry
    C-->>UI: 200, recorded with who and when
  else no row updated
    S->>DB: findByIdAndInvestigationId(actionId, investigationId)
    alt action exists
      C-->>UI: 409 Conflict
    else action missing from this investigation
      C-->>UI: 404 Not Found
    end
  end
```

The same diagram in UML notation is page *SD-S5* of [sequence-diagrams.drawio](../../2-design/diagrams/sequence/sequence-diagrams.drawio) (open it in draw.io).

## Issues and pull requests

Owner is the issue's assignee. Each pull request names its author and merge date (2026). "Also committed"
names anyone else who wrote at least 20% of the lines changed in that issue's own commits, usually
review fixes pushed to the branch. Checked against GitHub on 1 December 2026.

| Issue | Work | Owner | Pull requests | Also committed | State |
| --- | --- | --- | --- | --- | --- |
| [#239](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/239) | Postmortems API and the closure gate | Shane | [#264](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/264) (Shane, 11/15) | – | Done |
| [#240](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/240) | Follow-ups API | Shlok | [#275](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/275) (Shlok, 11/13), [#295](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/295) (Shane, 11/21) | – | Done |
| [#241](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/241) | Live updates pushed by the backend | Manan | [#293](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/293) (Manan, 11/20) | Shane | Done |
| [#242](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/242) | AI-2 AI SRE in the app, with Accept and Reject | Dhruva | [#257](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/257) (Dhruva, 11/19) | – | Done |
| [#243](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/243) | Insights API | Het | [#278](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/278) (Het, 11/15) | – | Done |
| [#244](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/244) | Insights page | Het | [#284](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/284) (Het, 11/15) | – | Done |
| [#245](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/245) | Postmortem editor and follow-ups | Bhakti | [#269](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/269) (Bhakti, 11/19), [#295](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/295) (Shane, 11/21) | – | Done |
| [#246](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/246) | AI-3 Drafting | Dhruva | [#258](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/258) (Dhruva, 11/20) | – | Done |
| [#247](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/247) | AI-4 Triage hint on the declare form | Himanshu | [#283](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/283) (Himanshu, 11/18) | – | Done |
| [#248](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/248) | MCP write tools: add a comment, acknowledge | Himanshu | [#282](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/282) (Himanshu, 11/18) | – | Done |
| [#249](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/249) | AI panel on the incident page | Bhakti | [#271](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/271) (Bhakti, 11/20) | Shane | Done |

## Verification

73 test cases were designed for this sprint in [test-cases.md](../../4-testing/test-cases.md#sprint-5) (41 automated, 32 passed), under 8 topics: Insights API, Live updates, AI incident panel, Follow-ups API, Insights page, Postmortems, Performance and latency, Accessibility pass. The current automated-suite run is recorded in the [testing summary](../../4-testing/testing-summary.md#1-at-a-glance).

## What slipped

Finished 20 November, four days after the milestone date. #295 later added an organization-wide follow-ups page, beyond #245's acceptance criteria.
