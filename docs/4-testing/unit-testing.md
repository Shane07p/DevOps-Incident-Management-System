# Unit testing, white-box testing and code coverage

How the unit tests are written (JUnit, pytest, Vitest), the white-box designs, and the coverage they reach. The plan behind the tests is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md), per-sprint results in [test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv). The [testing summary](testing-summary.md) has the numbers at a glance.

## 2. Unit testing: how we did it

**Rules we followed** (from [backend/AGENTS.md](../../backend/AGENTS.md#tests) and the
[test plan](test-plan.md#2-test-levels)):

- Each behaviour is tested at the one level that can check it. A rule with no database (status
  transitions, SLA arithmetic, on-call slot choice) gets a plain unit test; anything that depends on
  SQL, transactions or concurrency runs against a real PostgreSQL.
- Time is never read from the system clock. Code takes an injected `Clock`, and tests pass a fixed
  one, so a deadline test is exact to the second.
- A test must be able to fail: we never mock the rule or query under test. PIT checks this for the
  core rules ([mutation testing](mutation-testing.md)).
- A bug fix comes with a test that fails without the fix ([test plan §8](test-plan.md#8-defects)).
- Each case has an ID (`TC-FR-16.3c`) written in the test's display name or the Test column of
  [test-cases.md](test-cases.md), so a requirement can be followed to the test that checks it.

### Backend: JUnit Jupiter

1,304 tests across Spring integration tests, plain JUnit and Mockito tests, and jqwik properties. A boundary-value unit test of the SLA rule comes from `SlaTest`:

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

### Python services: pytest

- **ai-service**, 256 tests. Model calls use scripted providers or an HTTP stub. FastAPI's
  `dependency_overrides` swap the provider in endpoint tests. Live investigation tools use the
  supplied evidence bundle. Offline evaluation can also read demo-shop recordings from `ai-service/data/`.
- **demo-shop**, 104 tests: the fault switches, the control token, the OpenTelemetry export and the
  traffic generator.

### Frontend: Vitest (Mocha-style)

603 tests in 64 files, with Testing Library in jsdom. We don't use Mocha itself: Vitest is a
Mocha/Jest-compatible runner (`describe`, `it`, `expect`, hooks), chosen because it shares the Vite
build. Cypress, used for the end-to-end test ([system testing](system-testing.md#acceptance-testing)), runs its specs on Mocha. A UI test renders
a page or component with a mocked API (`fetch`), acts as a user would (`userEvent`), and checks what
the user sees, including controls restricted to individual roles.

### Integration tests

`@IntegrationTest` starts the whole backend against PostgreSQL 16 with pgvector in a Testcontainers
container, runs the real Flyway migrations, and rolls back after each test. Tests of a rollback or of
two requests at once run outside that transaction. Concurrency tests force the overlap with latches
instead of sleeps: `AcknowledgeRaceTest` (two people acknowledge at once; one wins, the other gets
409), `IncidentRoleRaceTest`, `PersonalAccessTokenRaceTest`, `RoleChangeRevocationRaceTest` and
`DeployConcurrencyTest`.

## 3. White-box testing

### Statement and branch coverage

JaCoCo (backend) and Vitest's V8 coverage (frontend) measure every build, and the build fails below
the floors in the [testing summary](testing-summary.md#1-at-a-glance). [Code coverage](#4-code-coverage) has the numbers per part.

### Basis path testing

**The transition check, `TransitionPolicy.isLegal(from, to)`.** It has ten decisions: two null checks, six
branches of the seven-case `switch (from)`, and two short-circuit ORs. So the cyclomatic complexity
is V(G) = 10 + 1 = 11, and 11 independent paths cover it. Each path has a case, TC-WB-01 to TC-WB-11,
tested in `TransitionPolicyTest.BasisPathTests`. The paths are listed in
[test-cases.md](test-cases.md#the-transition-check-transitionpolicyislegalfrom-to-84).

**The SLA check, `SlaCalculator.isBreached(start, stopOrNow, targetMinutes)`.** One statement,
`elapsed.compareTo(target) > 0`, with no branch: V(G) = 1, so basis path testing needs one test.
That one path is not enough for this rule, whose risk is the boundary (`>` against `>=`). The rule
is therefore covered by the three boundary-value cases TC-FR-16.3b to d and the property test
TC-FR-16.3g. PIT's boundary mutant, which turns `>` into `>=`, is killed by TC-FR-16.3c ([mutation testing](mutation-testing.md)).

## 4. Code coverage

### Backend by feature (JaCoCo)

| Package | Lines | Branches |
| --- | ---: | ---: |
| alert | 98.54% | 94.19% |
| audit | 100.00% | 90.62% |
| auth | 98.39% | 90.62% |
| catalog | 99.11% | 88.35% |
| common | 99.17% | 96.15% |
| deploy | 100.00% | 100.00% |
| event | 100.00% | 85.19% |
| followup | 100.00% | 97.62% |
| heartbeat | 100.00% | 88.89% |
| incident | 98.83% | 91.69% |
| insights | 100.00% | 98.08% |
| investigation | 99.26% | 93.94% |
| monitor | 99.60% | 83.33% |
| notification | 93.53% | 74.14% |
| org | 98.59% | 94.44% |
| postmortem | 98.77% | 90.00% |
| statuspage | 100.00% | 95.24% |
| telemetry | 96.15% | 88.70% |
| **All 369 classes** | **98.60%** | **90.76%** |

Instructions 98.33%, methods 97.83%.

### Python (pytest-cov, branch coverage)

| Service | File with the most uncovered code | Why |
| --- | --- | --- |
| ai-service, 82.95% lines | `record_scenario.py` (35%) | A command-line tool that records telemetry from the live demo shop and Grafana; only its control logic has tests |
| | `providers.py` (50%) | `OllamaProvider` needs a running Ollama, which CI doesn't have; the scripted provider is fully tested |
| | `retrieval_eval.py` (70%) | The retrieval evaluation's report formatting |
| demo-shop, 95.06% lines | `traffic.py` (78%), `queue.py` (80%) | Background traffic and queue loops; their decision logic is tested, their sleep-and-retry paths are not |

### Against the 100% target

Line coverage is 98.60% (backend), 95.71% (frontend), 95.06% (demo-shop) and 82.95% (ai-service).
The backend report records 67 uncovered lines and 161 uncovered branches. Python jobs enforce the
combined gates in the [testing summary](testing-summary.md#1-at-a-glance), introduced in PR #301.
