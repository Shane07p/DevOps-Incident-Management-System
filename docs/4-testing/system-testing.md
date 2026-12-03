# System testing: black box and acceptance

The black-box test design, the acceptance tests, and the test-case spreadsheet. The plan behind the tests is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md), per-sprint results in [test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv). The [testing summary](testing-summary.md) has the numbers at a glance.

## 5. System testing: black box and acceptance

### Black-box test design

520 of the 531 designed cases are black-box designs. Related categories are grouped below. The spreadsheet keeps each case's original technique:

| Technique | Cases | Typical use |
| --- | ---: | --- |
| Equivalence partitioning | 184 | Valid and invalid inputs: login fields, roles, severities, URLs |
| Negative testing | 95 | Missing fields, bad tokens, stale versions, edits to append-only records |
| Boundary value analysis | 67 | SLA deadlines, rate limits, failure thresholds, on-call shift edges, the 2-hour deploy window |
| Decision tables | 36 | Permissions (role × endpoint), alert deduplication, escalation, who may publish |
| State transition | 33 | The incident lifecycle: every legal and illegal transition |
| Concurrency | 28 | Two acknowledgements, alerts or comments at once |
| Other (scenarios, security, compatibility, resilience, …) | 77 | See the Technique column of [test-cases.csv](test-cases.csv) |

The API is black-box tested through HTTP with MockMvc. `SecurityMatrixTest` calls every endpoint as
Admin, Engineer, Viewer and an anonymous caller, and checks each answer. `OrgIsolationTest` checks
that no endpoint returns or changes another organization's data.

### Acceptance testing

- **Acceptance criteria.** Every user story in [user-stories.md](../1-requirements/user-stories.md)
  has acceptance criteria. [traceability.csv](traceability.csv) maps each functional requirement to
  the check that proves it: of its 108 rows, 78 are Passed with a date and commit, and the rest say
  why not (planned, partly done, deferred or out of scope).
- **End-to-end acceptance run.** `cypress/e2e/incident-flow.cy.ts` runs one complete incident in a
  real browser against the Compose stack, in CI on every pull request (TC-E2E-57a to e). The flow:
  1. Sign up and add an Engineer and a Viewer.
  2. Create a service and ingest a SEV2 alert.
  3. Acknowledge the incident and publish a public update.
  4. Resolve it, review the postmortem and add a follow-up.
  5. Close the incident and check Insights.

  It also checks what a Viewer may not do.
- **Sprint demos.** Sprint 1's 10-step manual demo in Chrome and Firefox is recorded in the [sprint plan](../3-project-management/sprint-plan.md#sprint-1-complete).

## 9. The test-case spreadsheet

[test-cases.csv](test-cases.csv) lists all 537 cases with these columns:
- Area, Topic and Section
- ID and Design (black or white box)
- Technique, Input or condition, Expected
- Test, Level and Status

Cases are grouped by area, then by topic. It is generated from [test-cases.md](test-cases.md) by
`python scripts/export_test_cases.py`, and the docs check fails if it is out of date, so the two
never disagree.

| Area | Cases |
| --- | ---: |
| Accounts and access | 89 |
| AI and MCP | 73 |
| Incident lifecycle and SLA | 56 |
| Collaboration, audit and history | 51 |
| Monitoring and telemetry | 63 |
| Service catalog | 48 |
| On-call, escalation and notifications | 56 |
| Postmortems, follow-ups and insights | 27 |
| Public status page | 17 |
| Operations | 15 |
| Alert intake | 13 |
| Non-functional | 13 |
| Other | 8 |
| End to end | 5 |
| User interface | 3 |
