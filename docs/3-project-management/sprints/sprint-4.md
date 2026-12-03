# Sprint 4

**Goal:** Many organizations use one deployment, and an incident shows the context needed to fix it: deploys, logs, metrics, runbooks, similar past incidents.

| | |
| --- | --- |
| Planned | Issues posted 31 October to 2 November; milestone due 10 November |
| Actual | Last Sprint 4 issue closed 15 November |
| Stories | US-12, US-15, US-17, US-19, US-20, US-25 to US-30 |
| Issues | 26 of 26 done |
| Pull requests | 32 merged, +28,937 / −1,801 lines |
| Contributors (pull requests) | Shane (10), Bhakti (5), Himanshu (5), Manan (4), Het (3), Shlok (2), Utsav B (2), Dhruva (1) |

## What was built

- **Organizations (D48):** sign-up creates an organization; every org-owned table carries `org_id`, filtered by Hibernate's `@TenantId`.
- **Access:** personal access tokens with their page.
- **Context on an incident:** deploy tracking, evidence links, logs and metrics through the backend with the logs explorer and metrics dashboards, runbooks per service, and the service map with dependencies and blast radius.
- **History:** the audit log API and page, and history search.
- **AI-1 Find similar:** pgvector in every environment, incident embeddings, similar incidents with a duplicate warning, and a retrieval evaluation.
- **Public status page:** customer updates, posting them, and the status page on real data.
- **MCP server:** read tools for AI clients.
- **SLA clocks:** due times and breaches on the board and the incident page.
- **Planning:** the stories, requirements and decisions for Sprint 4 (#149).

## Class diagrams

Two views of the domain model.

**The model at the end of Sprint 4.** Every entity as it stood when the sprint ended, traced to the sprint's pull requests: green classes are new in this sprint, amber ones changed (with the added members marked), grey ones are unchanged. The panel at the bottom lists what the sprint added and the PR for each change. [Full size (PDF)](../../2-design/diagrams/class/sprint-models/sprint-4-model.pdf).

![Domain model at the end of Sprint 4](../../2-design/diagrams/class/sprint-models/sprint-4-model.png)

**The classes Sprint 4 added, as they are in the code now.** Only this sprint's entities, with their associations to earlier classes (grey). Drawn from the JPA entities at submission, so a class also shows members later sprints added. Source: [sprint-class-diagrams.puml](../../2-design/diagrams/class/sprint-class-diagrams.puml); the whole model is [class-diagram.drawio](../../2-design/diagrams/class/class-diagram.drawio).

![Classes added in Sprint 4](../../2-design/diagrams/class/sprint-4-classes.svg)

## Sequence diagram

**Sign up and create an organization (FR-01.4 to FR-01.6, D48).** Source: `SignupService.signup`. The person, the org, and the Admin membership are created in one
transaction; every org-owned row afterwards carries this org's `org_id` (`@TenantId`).

```mermaid
sequenceDiagram
  autonumber
  actor V as Visitor
  participant UI as Sign-up page
  participant C as SignupController
  participant RL as RateLimitService
  participant S as SignupService
  participant DB as PostgreSQL
  participant A as AuditService
  participant Auth as AuthService
  V->>UI: email, name, password, organization name
  UI->>C: POST /api/auth/signup
  C->>RL: checkLogin(remoteAddr, sign-up)
  break over the sign-up rate limit
    C-->>UI: 429 Too Many Requests
  end
  C->>S: signup(request)
  S->>S: passwordEncoder.encode(password)
  loop up to 3 attempts, until created or a terminal failure
    S->>DB: new transaction: check email, create AppUser, Organization and ADMIN Membership
    alt email found or concurrent signup used it
      DB-->>S: email is already in use
    else slug taken since it was checked
      DB-->>S: unique key organization_slug_key
      Note over S: Retry in a new transaction unless this was the third attempt
    else created
      DB-->>S: membership
    end
  end
  break email is already in use
    S-->>C: ConflictException
    C-->>UI: 409 Conflict
  end
  break final slug attempt failed or another database error occurred
    S-->>C: creation failed
    C-->>UI: error response
  end
  S->>A: record(ORG_CREATED) in a second transaction, as the new org
  S->>Auth: issueToken(membership)
  Auth-->>S: JWT for this person in this org
  C-->>UI: 201, token, user, org
```

The same diagram in UML notation is page *SD-S4* of [sequence-diagrams.drawio](../../2-design/diagrams/sequence/sequence-diagrams.drawio) (open it in draw.io).

## Issues and pull requests

Owner is the issue's assignee. Each pull request names its author and merge date (2026). "Also committed"
names anyone else who wrote at least 20% of the lines changed in that issue's own commits, usually
review fixes pushed to the branch. Checked against GitHub on 1 December 2026.

| Issue | Work | Owner | Pull requests | Also committed | State |
| --- | --- | --- | --- | --- | --- |
| [#149](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/149) | Stories, requirements, and decisions for Sprint 4 | Shane | [#191](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/191) (Shane, 11/02), [#199](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/199) (Shane, 11/02) | – | Done |
| [#150](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/150) | pgvector in every environment | Manan | [#225](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/225) (Manan, 11/10) | – | Done |
| [#151](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/151) | Personal access tokens | Het | [#219](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/219) (Het, 11/08) | – | Done |
| [#152](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/152) | Deploy tracking | Het | [#227](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/227) (Het, 11/10) | – | Done |
| [#153](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/153) | Audit log API | Utsav B | [#179](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/179) (Utsav B, 11/04) | – | Done |
| [#154](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/154) | Service map: dependencies and blast radius | Utsav B | [#180](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/180) (Utsav B, 11/06) | Shane | Done |
| [#155](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/155) | Runbooks per service | Shane | [#220](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/220) (Shane, 11/08) | – | Done |
| [#156](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/156) | Logs and metrics API through the backend | Dhruva | [#234](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/234) (Dhruva, 11/12) | Shane | Done |
| [#157](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/157) | Evidence links on an incident | Bhakti | [#208](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/208) (Bhakti, 11/06) | – | Done |
| [#158](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/158) | History search | Manan | [#209](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/209) (Manan, 11/06) | – | Done |
| [#159](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/159) | AI-1 Find similar in the backend | Manan | [#226](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/226) (Manan, 11/10), [#228](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/228) (Manan, 11/11) | – | Done |
| [#160](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/160) | Public status page and customer updates | Shane | [#233](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/233) (Shane, 11/10) | – | Done |
| [#161](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/161) | AI-1 retrieval evaluation | Bhakti | [#175](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/175) (Bhakti, 11/02) | – | Done |
| [#162](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/162) | MCP server with read tools | Himanshu | [#213](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/213) (Himanshu, 11/12) | – | Done |
| [#163](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/163) | Logs explorer and metrics dashboards | Himanshu | [#211](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/211) (Himanshu, 11/12), [#281](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/281) (Himanshu, 11/15), [#290](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/290) (Shane, 11/17) | Shane | Done |
| [#164](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/164) | Public status page on real data, and posting updates | Bhakti | [#217](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/217) (Bhakti, 11/12), [#295](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/295) (Shane, 11/21), [#300](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/300) (Shane, 11/21) | Shane | Done |
| [#165](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/165) | Access tokens page | Het | [#236](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/236) (Het, 11/12) | – | Done |
| [#166](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/166) | Audit log page | Shane | [#221](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/221) (Shane, 11/08) | – | Done |
| [#167](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/167) | Service map page | Shane | [#222](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/222) (Shane, 11/08) | – | Done |
| [#168](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/168) | History search page | Himanshu | [#210](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/210) (Himanshu, 11/06) | – | Done |
| [#169](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/169) | Incident page: deploys, logs and charts, and evidence links | Bhakti | [#216](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/216) (Bhakti, 11/12) | Shane | Done |
| [#170](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/170) | Similar incidents and the duplicate warning | Himanshu | [#212](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/212) (Himanshu, 11/12) | – | Done |
| [#171](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/171) | SLA clocks and breaches on the board and incident page | Shlok | [#232](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/232) (Shlok, 11/13) | – | Done |
| [#172](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/172) | Runbooks pages | Bhakti | [#205](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/205) (Bhakti, 11/08) | – | Done |
| [#197](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/197) | Orgs and sign-up: backend | Shane | [#200](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/200) (Shane, 11/03) | – | Done |
| [#198](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/198) | Orgs and sign-up: frontend | Shlok | [#202](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/202) (Shlok, 11/03) | – | Done |

## Verification

202 test cases are listed for this sprint in [test-cases.md](../../4-testing/test-cases.md#sprint-4) (186 automated, 16 recorded as Passed), under 18 topics: Orgs and sign-up, Personal access tokens, Google and GitHub sign-in, Runbooks, Pages, Evidence links, History search, Audit log API, Deploy tracking, Logs and metrics through the backend, Each org's own Grafana, AI-1 Find similar, AI-2 AI SRE in the app with Accept and Reject, AI-3 drafting, AI-4 Triage hint on declare form, MCP server, Public status page, Status-pages management screen. The current automated-suite run is recorded in the [testing summary](../../4-testing/testing-summary.md#1-at-a-glance).

## What slipped

Most work merged 6 to 12 November; the logs explorer follow-up merged 15 November.
