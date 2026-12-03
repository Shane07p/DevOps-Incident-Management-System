# Testing Summary

How Settle is tested, and what the tests showed. The automated-suite snapshot is from 2 December 2026
on PR #317 at `ddbe45a`. Acceptance, performance and accessibility sections cite their own runs. The plan behind the tests
is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md) (and, as a
spreadsheet grouped by topic, [test-cases.csv](test-cases.csv)), per-sprint results in
[test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv).

## 1. At a glance

| Part | Framework | Tests | Lines | Branches | Floor that fails the build |
| --- | --- | ---: | ---: | ---: | --- |
| Backend (Java) | JUnit Jupiter, Mockito, AssertJ, jqwik, Spring Boot Test, Testcontainers | 1,304 | 98.60% (4,722 / 4,789) | 90.76% (1,581 / 1,742) | lines 98%, branches 90% (JaCoCo) |
| Frontend (TypeScript) | Vitest, Testing Library, jsdom, axe-core, fast-check | 603 in 64 files | 95.71% (2,928 / 3,059) | 90.30% (2,544 / 2,817) | statements 94%, branches 89%, functions 90%, lines 94% |
| ai-service (Python) | pytest, pytest-cov | 256 | 82.95% (1,742 / 2,100) | 70.24% (517 / 736) | 78% combined line and branch (measured 79.65%) |
| demo-shop (Python) | pytest, pytest-cov | 104 | 95.06% (809 / 851) | 84.21% (128 / 152) | 90% combined line and branch (measured 93.42%) |
| End to end | Cypress | 1 spec, 1 browser test spanning 5 designed cases | n/a | n/a | Runs in CI on every pull request |
| Mutation | PIT (STRONGER mutators) | 28 mutants | n/a | n/a | 95% killed; measured 96% (27 / 28) |

Every test passed in these runs: backend `Tests run: 1304, Failures: 0, Errors: 0`, frontend
`Tests 603 passed (603)`, ai-service `256 passed`, demo-shop `104 passed`.
[CI run 46918437709](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/46918437709)
passed every job, Cypress included, on the same commit.

[test-cases.md](test-cases.md) holds 537 designed cases: 452 tagged Automated, 79 recorded as
Passed with their date and commit, and 6 manual. There are 526 black-box and 11 white-box designs.
TC-FR-14.1f has database coverage for an unknown criticality. The API test covers a missing criticality.

## 2. The testing documents

| Document | What it covers |
| --- | --- |
| [unit-testing.md](unit-testing.md) | Unit testing and how it was done (JUnit, pytest, Vitest), white-box testing, code coverage |
| [system-testing.md](system-testing.md) | System testing: black-box test design, acceptance testing, the test-case spreadsheet |
| [gui-testing.md](gui-testing.md) | GUI testing: component and page tests, the end-to-end test, accessibility |
| [mutation-testing.md](mutation-testing.md) | Mutation testing with PIT |
| [non-functional-testing.md](non-functional-testing.md) | Non-functional testing, with the [NFR verification report](nfr-verification-report.md) |
| [test-plan.md](test-plan.md), [test-cases.md](test-cases.md), [test-report.md](test-report.md), [traceability.csv](traceability.csv) | The plan, every designed case, results per sprint, and the requirement-to-test map |

## 3. Running the tests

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
