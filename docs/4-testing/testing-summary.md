# Testing Summary

How Settle is tested, and what the tests showed. Every number here was measured on 1 December 2026
at commit `892adb3` (the head of PR #303), unless a row names another run. The plan behind the tests
is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md) (and, as a
spreadsheet grouped by topic, [test-cases.csv](test-cases.csv)), per-sprint results in
[test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv).

## 1. At a glance

| Part | Framework | Tests | Lines | Branches | Floor that fails the build |
| --- | --- | ---: | ---: | ---: | --- |
| Backend (Java) | JUnit 5, Mockito, AssertJ, jqwik, Spring Boot Test, Testcontainers | 1,280 in 133 classes | 98.75% (4,568 / 4,626) | 91.40% (1,530 / 1,674) | lines 93%, branches 80% (JaCoCo) |
| Frontend (TypeScript) | Vitest, Testing Library, jsdom, axe-core, fast-check | 578 in 61 files | 95.75% (2,840 / 2,966) | 90.72% (2,486 / 2,740) | statements 89%, branches 82%, functions 86%, lines 91% |
| ai-service (Python) | pytest, pytest-cov | 256 | 82.95% (1,742 / 2,100) | 70.24% (517 / 736) | None yet (#297) |
| demo-shop (Python) | pytest, pytest-cov | 95 | 93.81% (742 / 791) | 81.69% (116 / 142) | None yet (#297) |
| End to end | Cypress | 1 spec, 5 cases | n/a | n/a | Runs in CI on every pull request |
| Mutation | PIT (STRONGER mutators) | 28 mutants | n/a | n/a | 95% killed; measured 96% (27 / 28) |

Every test passed in these runs: backend `Tests run: 1280, Failures: 0, Errors: 0`, frontend
`Tests 578 passed (578)`, ai-service `256 passed`, demo-shop `95 passed`. CI run
[46256389722](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/46256389722)
passed every job, Cypress included, on the same commit.

[test-cases.md](test-cases.md) holds 505 designed cases: 424 automated on the branch, 74 recorded as
Passed with their date and commit, 6 run by hand, and 1 without a test yet (TC-FR-14.1f: only a
missing criticality is checked, not an invalid one). By how each case was chosen: 494 black box and 11 white box (basis path).

## 2. Unit testing: how we did it

**Rules we followed** (from [backend/AGENTS.md](../../backend/AGENTS.md#tests) and the
[test plan](test-plan.md#2-test-levels)):

- Each behaviour is tested at the one level that can check it. A rule with no database (status
  transitions, SLA arithmetic, on-call slot choice) gets a plain unit test; anything that depends on
  SQL, transactions or concurrency runs against a real PostgreSQL.
- Time is never read from the system clock. Code takes an injected `Clock`, and tests pass a fixed
  one, so a deadline test is exact to the second.
- A test must be able to fail: we never mock the rule or query under test. PIT checks this for the
  core rules (section 6).
- A bug fix comes with a test that fails without the fix ([test plan §8](test-plan.md#8-defects)).
- Each case has an ID (`TC-FR-16.3c`) written in the test's display name or the Test column of
  [test-cases.md](test-cases.md), so a requirement can be followed to the test that checks it.

### 2.1 Backend: JUnit 5

1,280 tests in 133 classes. 78 classes start the Spring application (integration level, section 2.4);
the rest are plain JUnit, Mockito and jqwik tests. A boundary-value unit test of the SLA rule, from
`SlaTest`:

```java
@Test
@DisplayName("TC-FR-16.3c: Elapsed time exactly T is not breached")
void elapsedExactlyAtTargetIsNotBreached() {
    Instant now = START.plus(Duration.ofMinutes(TARGET_MINUTES));
    assertThat(SlaCalculator.isBreached(START, now, TARGET_MINUTES)).isFalse();
}
```

Its neighbours check T − 1 minute (not breached) and T + 1 second (breached), the three values
around the boundary. Property-based tests (jqwik) check the same rules on generated inputs:
`SlaPropertyTest` for any start and target, and `TransitionPolicyPropertyTest` for all 49 status
pairs, shrinking a failure to its smallest case.

Rules checked by the build itself: `ArchitectureTest` fails when an entity has a setter, a controller
returns an entity, an endpoint is undocumented, code reads the time without `Clock`, or Jackson 2 is
imported. `SecurityMatrixTest` fails when an endpoint has no row for every role.

### 2.2 Python services: pytest

- **ai-service**, 256 tests. The agent loop, tools, drafting and triage run against fixed sample
  responses: a scripted `MockProvider` stands in for the language model, and FastAPI's
  `dependency_overrides` swap the provider in endpoint tests. The investigation tools read recorded
  telemetry from the real demo shop (`ai-service/data/`), so no test needs Ollama or the network.
- **demo-shop**, 95 tests: the fault switches, the control token, the OpenTelemetry export and the
  traffic generator.

### 2.3 Frontend: Vitest (Mocha-style)

578 tests in 61 files, with Testing Library in jsdom. We don't use Mocha itself: Vitest is a
Mocha/Jest-compatible runner (`describe`, `it`, `expect`, hooks), chosen because it shares the Vite
build. Cypress, used for the end-to-end test (section 5), runs its specs on Mocha. Each test renders
a page or component with a mocked API (`fetch`), acts as a user would (`userEvent`), and checks what
the user sees, including what each role is not shown.

### 2.4 Integration tests

`@IntegrationTest` starts the whole backend against PostgreSQL 16 with pgvector in a Testcontainers
container, runs the real Flyway migrations, and rolls back after each test. Tests of a rollback or of
two requests at once run outside that transaction. Concurrency tests force the overlap with latches
instead of sleeps: `AcknowledgeRaceTest` (two people acknowledge at once; one wins, the other gets
409), `IncidentRoleRaceTest`, `PersonalAccessTokenRaceTest`, `RoleChangeRevocationRaceTest` and
`DeployConcurrencyTest`.

## 3. White-box testing

### 3.1 Statement and branch coverage

JaCoCo (backend) and Vitest's V8 coverage (frontend) measure every build, and the build fails below
the floors in section 1. Section 4 has the numbers per part.

### 3.2 Basis path testing

**The transition check, `TransitionPolicy.isLegal(from, to)`.** Its control-flow graph is
[transition-policy-cfg.svg](transition-policy-cfg.svg). It has ten decisions: two null checks, six
branches of the seven-case `switch (from)`, and two short-circuit ORs. So the cyclomatic complexity
is V(G) = 10 + 1 = 11, and 11 independent paths cover it. Each path has a case, TC-WB-01 to TC-WB-11,
tested in `TransitionPolicyTest.BasisPathTests`. The paths are listed in
[test-cases.md](test-cases.md#the-transition-check-transitionpolicyislegalfrom-to-84).

**The SLA check, `SlaCalculator.isBreached(start, stopOrNow, targetMinutes)`.** One statement,
`elapsed.compareTo(target) > 0`, with no branch: V(G) = 1, so basis path testing needs one test.
That one path is not enough for this rule, whose risk is the boundary (`>` against `>=`). The rule
is therefore covered by the three boundary-value cases TC-FR-16.3b to d and the property test
TC-FR-16.3g. PIT's boundary mutant, which turns `>` into `>=`, is killed by TC-FR-16.3c (section 6).

## 4. Code coverage

### 4.1 Backend by feature (JaCoCo)

| Package | Lines | Branches |
| --- | ---: | ---: |
| alert | 98.54% | 94.19% |
| audit | 100% | 90.62% |
| auth | 98.45% | 90.91% |
| catalog | 99.11% | 88.35% |
| common | 99.15% | 96.15% |
| deploy | 100% | 100% |
| event | 100% | 85.19% |
| followup | 100% | 97.62% |
| heartbeat | 100% | 88.89% |
| incident | 98.85% | 91.69% |
| insights | 100% | 98.08% |
| investigation | 99.26% | 93.94% |
| monitor | 98.39% | 83.33% |
| notification | 100% | 100% |
| org | 98.59% | 94.44% |
| postmortem | 98.77% | 90.00% |
| statuspage | 100% | 95.24% |
| telemetry | 96.13% | 88.57% |
| **All 357 classes** | **98.75%** | **91.40%** |

Instructions 98.46%, methods 97.84%.

### 4.2 Python (pytest-cov, branch coverage)

| Service | File with the most uncovered code | Why |
| --- | --- | --- |
| ai-service, 82.95% lines | `record_scenario.py` (35%) | A command-line tool that records telemetry from the live demo shop and Grafana; only its control logic has tests |
| | `providers.py` (50%) | `OllamaProvider` needs a running Ollama, which CI doesn't have; the scripted provider is fully tested |
| | `retrieval_eval.py` (70%) | The retrieval evaluation's report formatting |
| demo-shop, 93.81% lines | `traffic.py` (78%), `queue.py` (80%) | Background traffic and queue loops; their decision logic is tested, their sleep-and-retry paths are not |

### 4.3 Against the 100% target

None of the parts is at 100%. Line coverage is 98.75% (backend), 95.75% (frontend), 93.81%
(demo-shop) and 82.95% (ai-service). The backend misses 58 lines and 144 branches, most of them in
`telemetry`, `monitor` and `catalog`. The Python numbers were measured for this summary; CI does not
enforce a floor for them yet (#297, PR #301).

## 5. System testing: black box and acceptance

### 5.1 Black-box test design

494 of the 505 designed cases were chosen from the specification, not the code:

| Technique | Cases | Typical use |
| --- | ---: | --- |
| Equivalence partitioning | 177 | Valid and invalid inputs: login fields, roles, severities, URLs |
| Negative testing | 91 | Missing fields, bad tokens, stale versions, edits to append-only records |
| Boundary value analysis | 71 | SLA deadlines, rate limits, failure thresholds, on-call shift edges, the 2-hour deploy window |
| Decision tables | 36 | Permissions (role × endpoint), alert deduplication, escalation, who may publish |
| State transition | 32 | The incident lifecycle: every legal and illegal transition |
| Concurrency | 27 | Two acknowledgements, alerts or comments at once |
| Other (scenarios, security, compatibility, resilience, …) | 60 | See the Technique column of [test-cases.csv](test-cases.csv) |

The API is black-box tested through HTTP with MockMvc. `SecurityMatrixTest` calls every endpoint as
Admin, Engineer, Viewer and an anonymous caller, and checks each answer. `OrgIsolationTest` checks
that no endpoint returns or changes another organization's data.

### 5.2 Acceptance testing

- **Acceptance criteria.** Every user story in [user-stories.md](../1-requirements/user-stories.md)
  has acceptance criteria. [traceability.csv](traceability.csv) maps each functional requirement to
  the check that proves it: of its 107 rows, 74 are Passed with a date and commit, and the rest say
  why not (planned, partly done, deferred or out of scope).
- **End-to-end acceptance run.** `cypress/e2e/incident-flow.cy.ts` runs one complete incident in a
  real browser against the Compose stack, in CI on every pull request (TC-E2E-57a to e). The flow:
  1. Sign up and add an Engineer and a Viewer.
  2. Create a service and ingest a SEV2 alert.
  3. Acknowledge the incident and publish a public update.
  4. Resolve it, review the postmortem and add a follow-up.
  5. Close the incident and check Insights.

  It also checks what a Viewer may not do.
- **Sprint demos.** Each sprint ended with a manual demo in Chrome and Firefox; Sprint 1's 10-step
  demo is recorded in the [sprint plan](../3-project-management/sprint-plan.md#sprint-1-complete).

## 6. Mutation testing

PIT runs in CI after the backend tests, on the two core rule classes (`TransitionPolicy`,
`SlaCalculator`) with the STRONGER mutator group, and fails the build below 95% killed.

| Mutator | Killed | Survived |
| --- | ---: | ---: |
| Remove conditional (equality, if and else) | 19 | 1 |
| Remove conditional (order, if and else) | 2 | 0 |
| Boolean true return values | 3 | 0 |
| Conditionals boundary | 1 | 0 |
| Null return values | 1 | 0 |
| Switch | 1 | 0 |
| **Total: 28 mutants** | **27 (96%)** | **1** |

The survivor is in `TransitionPolicy.isLegal`: the `to == null` check replaced by `false`. It is
an equivalent mutant: without that check, every `switch` case compares `to` with `==` against a
constant and returns false for null anyway, so no test can tell the mutant apart. The report is the
`backend-mutation` CI artifact.

## 7. GUI testing

| Kind | Tool | What it covers | Cases |
| --- | --- | --- | ---: |
| Component and page tests | Vitest, Testing Library | Forms and field errors, what each role sees, loading, empty and error states, dialogs and focus | 123 designed cases (Level column of [test-cases.csv](test-cases.csv)); 578 tests in all |
| End to end | Cypress | The complete incident flow in a browser (section 5.2) | 5 |
| Accessibility, automated | axe-core in Vitest | No serious or critical WCAG violations; keyboard focus moves into dialogs and back out | Part of the suite |
| Accessibility, browser | Edge with axe-core | 0 colour-contrast violations on 5 main pages in light and dark themes; Tab order on Home ([report](test-report.md#sprint-6--accessibility-pass-issue-251)) | TC-A11Y-01 to 04 |
| Manual | Chrome, Firefox, Edge; desktop and 390 px | Sprint demos and page checks | Rows marked Manual |

## 8. Non-functional testing

| Quality | How | Result |
| --- | --- | --- |
| Performance (NFR-01), local | k6, 1,000 seeded incidents, 10 virtual users | Board p95 52.89 ms, detail p95 25.03 ms (target 2 s); alert intake p95 20.39 ms grouping and 37.88 ms new-incident at 10 alerts/s (target 1 s); 0% failures |
| Performance, deployed | k6 against Render and Supabase, 18 Nov 2026 | Board p95 709 ms and detail p95 806 ms pass; alert intake p95 3.12 s fails the 1 s target on the free tier ([report](test-report.md#deployed-low-load-run-render--supabase)) |
| Security | `SecurityMatrixTest`, `OrgIsolationTest`, rate-limit boundary tests, token and webhook tests, the monitor and telemetry address guards (DNS rebinding), Gitleaks secret scan and CodeQL in CI | All pass |
| Accessibility | Section 7 | WCAG AA contrast met on the audited pages |
| Reliability | Database backup and restore checks (TC-OPS-DBa to j) and demo warm-up checks (TC-OPS-253a to e) in CI; `deploy-check.yml` checks every deploy of `main` | All pass |
| AI quality | `ai_evaluation.py` (#252): AI-2 and AI-3 are scripted pipeline checks; AI-4 runs the real triage rules on 25 labelled cases | AI-4 accuracy 11 / 25 (44%), re-run on 1 Dec 2026; no live-model accuracy is claimed ([report](test-report.md#sprint-6--ai-evaluation-runs-issue-252)) |

## 9. The test-case spreadsheet

[test-cases.csv](test-cases.csv) lists all 505 cases with these columns:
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
| Incident lifecycle and SLA | 53 |
| Collaboration, audit and history | 51 |
| Monitoring and telemetry | 50 |
| Service catalog | 48 |
| On-call, escalation and notifications | 48 |
| Postmortems, follow-ups and insights | 27 |
| Public status page | 17 |
| Operations | 15 |
| Alert intake | 13 |
| Non-functional | 13 |
| End to end | 5 |
| User interface | 3 |

## 10. Running the tests

```bash
cd backend && ./mvnw verify                      # JUnit + JaCoCo report in target/site/jacoco (needs Docker)
cd backend && ./mvnw org.pitest:pitest-maven:mutationCoverage   # PIT report in target/pit-reports
cd frontend && npm run test:coverage             # Vitest + coverage in coverage/
cd frontend && npx cypress run                   # end to end, against the Compose stack
cd ai-service && pytest --cov=. --cov-branch     # needs pytest-cov
cd demo-shop && pytest --cov=demo_shop --cov-branch
python scripts/export_test_cases.py              # regenerate test-cases.csv
python scripts/check_docs.py                     # docs check
```
