# Testing Summary

How Settle is tested, and what the tests showed. The automated-suite snapshot is from 3 December 2026
on PR #317 at `c6ea587`. Acceptance, performance and accessibility sections cite their own runs. The plan behind the tests
is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md) (and, as a
spreadsheet grouped by topic, [test-cases.csv](test-cases.csv)), per-sprint results in
[test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv).

## 1. At a glance

| Part | Framework | Tests | Lines | Branches | Floor that fails the build |
| --- | --- | ---: | ---: | ---: | --- |
| Backend (Java) | JUnit Jupiter, Mockito, AssertJ, jqwik, Spring Boot Test, Testcontainers | 1,319 | 98.81% (4,743 / 4,800) | 91.80% (1,601 / 1,744) | lines 98.7%, branches 91.5% (JaCoCo) |
| Frontend (TypeScript) | Vitest, Testing Library, jsdom, axe-core, fast-check | 767 in 89 files | 100% (3,044 / 3,044) | 97.45% (2,679 / 2,749) | statements 100%, branches 96.5%, functions 100%, lines 100% |
| ai-service (Python) | pytest, pytest-cov | 407 | 100% (2,095 / 2,095) | 99.73% (726 / 728) | 99% combined line and branch (measured 99.93%) |
| demo-shop (Python) | pytest, pytest-cov | 123 | 100% (849 / 849) | 100% (148 / 148) | 100% combined line and branch |
| End to end | Cypress | 1 spec, 1 browser test spanning 5 designed cases | n/a | n/a | Runs in CI on every pull request |
| Mutation | PIT (STRONGER mutators) | 28 mutants | n/a | n/a | 95% killed; measured 96% (27 / 28) |

Frontend statement coverage was 100% (3,419 / 3,419) and function coverage was 100% (1,333 / 1,333).
`mcp_server.py`, `metric_baseline.py` and `recorded_tools.py` reached 100% line and branch coverage.
The remaining gaps were 57 backend lines, 143 backend branches, 70 frontend branches and two
HTTP-client lifecycle branches in `ai-service/main.py`.
[CI run 47089021417](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/47089021417)
passed all four test suites, Cypress and the 95% mutation gate. It contains the test logs and
coverage artifacts.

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
