# Test Plan

How Settle is tested across all six sprints and their follow-up changes, who tests it, and how results are recorded. The test
cases are in [test-cases.md](test-cases.md), the results in [test-report.md](test-report.md), and
the requirement-to-test map in [traceability.csv](traceability.csv).

## 1. Scope

The [sprint records](../3-project-management/sprints/README.md) define the feature scope. The test groups are:

| Sprint | Coverage |
| --- | --- |
| 1 | Login, roles, service catalog, incident creation, SLA targets and clocks, audit |
| 2 | Tool tokens, alert intake and deduplication, rate limits, schedules, notifications, monitors and heartbeats |
| 3 | Acknowledgement and version races, lifecycle, escalation, incident roles, comments and corrections, Grafana alert rules |
| 4 | Signup, org isolation, identity and access tokens, deploys, service map, runbooks, public status, telemetry, embeddings and history search, MCP reads |
| 5 | Postmortems, follow-ups, insights, live updates, AI investigation, drafts and triage, MCP writes |
| 6 and follow-ups | Cypress incident flow, AI evaluation, accessibility, local and deployed load checks, operations scripts, Grafana settings, email, account profile, and regression checks |

The [test report](test-report.md) distinguishes scripted AI checks, rule-based triage, and live-model
evidence. It also records the manual demos that have evidence and the missing ones. The deployed run
measured a 29-incident workload; deployed board latency at 1,000 incidents and the NFR-03 capacity
target remain unverified.

## 2. Test levels

| Level | What it checks | Tools | Where it runs |
| --- | --- | --- | --- |
| Unit | Rules with no database: status transitions, SLA arithmetic, on-call slot choice | JUnit Jupiter, a controlled `Clock` | Every build |
| Integration | Saving and reading data, transactions and rollback, concurrency, migrations, append-only tables | Spring Boot tests with Testcontainers PostgreSQL 16 (`@IntegrationTest`) | Every build |
| API and security | Status codes, validation errors, and permissions for every endpoint and role | MockMvc, `SecurityMatrixTest` | Every build |
| Frontend component | Forms, field errors, role-based screens, the API client | Vitest, Testing Library, jsdom | Every build |
| Accessibility | WCAG AA axe rules (no serious/critical violations), keyboard navigation, focus trap/restore | axe-core in Vitest, Testing Library, jsdom; manual browser contrast audits | Every build (automated checks); manual audits at sprint end |
| AI service | Endpoints, contracts, and failure handling with fixed sample responses | pytest | Every build |
| Property-based | Rules that must hold for every input: the SLA breach rule, the lifecycle, on-call coverage | jqwik (backend), fast-check (frontend) | Every build |
| Mutation | Whether the tests catch small bugs in the transition and SLA rules | PIT | Every build, after the backend tests; fails below 95% |
| Secret scan | A token, key, or password anywhere in the history | Gitleaks (`.gitleaks.toml`); optional pre-commit hook | Every build |
| Demo readiness | Warm-up exit codes, required health checks, rejected traffic, retries, and internal targets | Bash with a curl stub (`scripts/test_demo_warmup.sh`) | Every build |
| Backup and restore | Flyway database backup, restore and comparison | `scripts/test_db_backup.sh` and Docker PostgreSQL | Every build |
| Manual acceptance | The sprint demo, in Chrome and Firefox | People | End of each sprint |
| End to end | One complete incident flow in a browser, including active-incident Viewer restrictions and comments after closure | Cypress against the Compose stack; `incident-flow.cy.ts` in the CI `e2e` job | Every build |
| Performance | NFR-01 latency and throughput, with dataset size and load reported per run | k6 | Local and deployed, Sprint 6 |

Each behaviour is tested at the one level that can verify it best; the same rule is not repeated
at three levels (see the [testing table in backend/AGENTS.md](../../backend/AGENTS.md#tests)).

## 3. Test design techniques

Every test case in [test-cases.md](test-cases.md) names the technique used to choose it.

| Technique | Used for |
| --- | --- |
| Equivalence partitioning | Valid and invalid inputs: login fields, roles, severities, criticality |
| Boundary value analysis | SLA deadlines, password length, on-call shift edges, failure thresholds, rate limits |
| Decision tables | Permissions (role × endpoint), alert deduplication, escalation eligibility |
| State transition testing | The incident lifecycle: every legal and illegal transition |
| Concurrency testing | Two acknowledgements at once, simultaneous alerts, simultaneous comments |
| Negative testing | Missing fields, bad tokens, stale versions, edits to append-only records |
| Statement and branch coverage (white box) | Measured on every build with JaCoCo (backend) and Vitest (frontend) |
| Basis path testing (white box) | The transition check and the SLA check: control-flow graph, cyclomatic complexity, one test per independent path |
| Property-based testing | Generated inputs for the SLA rule, all 49 transition pairs, and on-call coverage; a failure shrinks to the smallest case (TC-FR-16.3g, TC-FR-06.3b, TC-FR-15.2f) |
| Mutation testing | PIT on the transition and SLA classes, with the STRONGER mutators |

## 4. Environments and test data

| Environment | Used for |
| --- | --- |
| Local | Developers run `./mvnw verify` and `npm test`. Integration tests need Docker running |
| CI (GitHub Actions) | Every pull request and every push to `main`: all automated tests, coverage, and reports |
| Deployed (Vercel, Render, Supabase) | Manual acceptance at the end of each sprint; k6 in Sprint 6 |

- **Test data:** integration tests use fixtures and roll back when possible. Tests that exercise
  commits or races clean up committed rows. Cypress uses disposable Compose data. Browser audits
  name their fixtures, k6 documents its seed and workload, and recorded telemetry carries provenance.
- **Time:** code that reads the time takes an injected `Clock`, so tests set the time exactly.

## 5. Entry and exit criteria

**A work item can start when** its issue has acceptance criteria, the API shape is posted, and the
issue lists the test case IDs it must automate.

**A pull request can merge when:**
1. The test cases listed in its issue are automated and pass in CI.
2. The test output is pasted into the PR.
3. New endpoints have their rows in `SecurityMatrixTest`.
4. Coverage of the changed files is shown in the PR comment. No minimum is set yet.

**A sprint is finished when:**
1. Every test case planned for the sprint passes, or has an open defect and a reason.
2. The sprint demo passed in Chrome and Firefox, with the versions recorded.
3. PIT has run on the rule classes and its score is recorded.
4. The sprint's section in [test-report.md](test-report.md) and the rows in
   [traceability.csv](traceability.csv) are updated with real results only.

The report records absent manual evidence as missing. A green CI suite is evidence for its automated
cases; a demo needs its own run record.

## 6. Responsibilities

| Who | Does |
| --- | --- |
| The author of each feature | Designs and automates the test cases for it, in the same PR |
| Shane (reviewer) | Checks in review that the listed test cases are covered and meaningful; runs PIT and the manual demo; writes the sprint's test report (#58) |
| Everyone | Reports bugs they find as GitHub issues with the bug template |

## 7. Coverage and mutation

- **Backend:** JaCoCo measures line and branch coverage on every build. The HTML report is saved as
  the `backend-coverage` artifact, and each PR gets a comment with overall and changed-file coverage.
- **Frontend:** Vitest measures coverage over every source file, including files no test imports.
  The report is saved as the `frontend-coverage` artifact.
- **AI service:** pytest-cov measures line and branch coverage over application source (`ai-service/*.py`),
  excluding tests. The HTML report is saved as the `ai-service-coverage` artifact.
- **Demo shop:** pytest-cov measures line and branch coverage over the demo shop source (`demo_shop/`),
  excluding tests. The HTML report is saved as the `demo-shop-coverage` artifact.
- **Mutation:** PIT runs in CI after the backend tests, on the transition and SLA classes with the STRONGER
  mutators, and fails below a 95% mutation score. On 17 Nov 2026 it made 28 mutants and killed 27 (96%). The
  survivor drops the `to == null` check in `TransitionPolicy`: every case then compares `to` with `==` and returns
  false, so nothing changes (an equivalent mutant). The report is the `backend-mutation` artifact.
- **Targets:** the build fails below these floors, set a point or two under `main` on 17 Nov 2026 (Java and frontend)
  and under CI run [46621596548](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/46621596548)
  on 1 Dec 2026 (Python services; the same run, with the floor set to 99%, shows both jobs failing). Raise them as coverage grows; never lower them to make a pull request pass.

  | Part | Floor | `main`, 17 Nov 2026 | `main`, 21 Nov 2026 (`30fa1d7`) |
  | --- | --- | --- | --- |
  | Backend (JaCoCo, `pom.xml`) | lines 98%, branches 90% (raised 1 Dec 2026; run: lines 98.75%, branches 91.40%) | lines 94.78%, branches 81.56% | lines 97.93%, branches 90.82% |
  | Frontend (Vitest, `vite.config.ts`) | statements 94%, branches 89%, functions 90%, lines 94% (raised 1 Dec 2026; run: 94.99%, 90.69%, 92.06%, 95.75%) | statements 90.51%, branches 83.48%, functions 87.14%, lines 91.97% | statements 94.11%, branches 90.56%, functions 90.19%, lines 94.87% |
  | AI service (CI job, `.coveragerc`) | 78% combined line and branch (`--cov-fail-under=78`) | – | 79.65% combined: lines 83.07%, branches 69.81% (CI, 1 Dec 2026) |
  | Demo shop (CI job, `.coveragerc`) | 90% combined line and branch (`--cov-fail-under=90`) | – | 92.39% combined: lines 94.31%, branches 81.69% (CI, 1 Dec 2026) |
  | Mutation (PIT, `pom.xml`) | 95% | 96% (27 of 28) | 96% (27 of 28) |

## 8. Defects

- Every bug is a GitHub issue made with the **bug template**, labelled `bug`.
- The issue says what happened, what was expected, and how to reproduce it.
- The fixing PR links the issue and adds a test that fails without the fix.
- Each sprint's report lists the defects found and fixed.

## 9. Deliverables

| Deliverable | Where |
| --- | --- |
| Test plan | This file |
| Test cases | [test-cases.md](test-cases.md) |
| Test cases as a spreadsheet, grouped by topic | [test-cases.csv](test-cases.csv) (generated) |
| Testing summary: how each kind of testing was done, with the numbers | [testing-summary.md](testing-summary.md) |
| Test report per sprint | [test-report.md](test-report.md) |
| Requirement-to-test map | [traceability.csv](traceability.csv) |
| Test, coverage, and mutation reports | CI artifacts: `backend-test-reports`, `backend-coverage`, `frontend-coverage`; PIT's HTML report |

## 10. Risks

| Risk | What we do |
| --- | --- |
| Three sprints in one week leave little time for tests | A PR without its listed tests is not merged |
| Integration tests need Docker, which not everyone runs | CI runs them on every PR; the PR shows the result |
| Concurrency tests can be flaky | Force the overlap: hold the first transaction open, and start the second only once it is blocked on a lock (as `OnCallServiceTest` does). Never rely on a fixed sleep |
| Tests that depend on the time | Inject `Clock`; never call `now()` directly |
| A test passes without checking anything | PIT's mutation score exposes it |
