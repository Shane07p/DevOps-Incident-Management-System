# Test report

Real results only. Every number names its source: a CI run, or a local run with its date and commit. The
[test plan](test-plan.md) says what is run and the [test cases](test-cases.md) what each test checks.

## Results per sprint

Each sprint is measured on the first green CI run on `main` after its last issue closed. Backend coverage
is JaCoCo; frontend coverage is Vitest. Every listed run had 0 failing and 0 skipped tests.

| Sprint | Run | Backend tests | Frontend tests | AI service / demo shop | Backend lines / branches | Frontend lines / branches | Mutation (PIT) |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| Baseline, 17 Oct | local, `c1e5576` | not measured | — | — | — | 65.15% / 65.90% | — |
| 1 | [40382679122](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/40382679122), `b3d7e64`, 26 Oct | 231 | 43 | 35 / 35 | 94.97% / 70.24% | 48.03% / 34.56% | 5 of 7 killed, 0 survived (local, 27 Oct) |
| 2 | [43406603087](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/43406603087), `8788ba7`, 13 Nov | 898 | 226 | 174 / 92 | 94.37% / 80.21% | 72.97% / 63.69% | not run |
| 3 | [43455414566](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/43455414566), `e89519c`, 13 Nov | 904 | 307 | 174 / 95 | 94.37% / 80.21% | 74.50% / 64.53% | not run |
| 4 | [43741333114](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/43741333114), `d6e7f95`, 15 Nov | 985 | 386 | 174 / 95 | 94.78% / 81.56% | 91.89% / 83.43% | not run |
| 5 | [44709780165](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/44709780165), `b2556c2`, 20 Nov | 1,108 | 450 | 258 / 95 | 94.54% / 80.26% | 92.16% / 83.19% | 27 of 28 (96%), in CI from #292 |
| 6 | [44876326273](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/44876326273), `a4ec194`, 21 Nov | 1,108 | 462 | 258 / 95 | 94.60% / 80.32% | 92.02% / 83.55% | 27 of 28 (96%) |
| Final, 3 Dec | [47089021417](https://github.com/Shane07p/DevOps-Incident-Management-System/actions/runs/47089021417), `c6ea587` | 1,319 | 767 | 407 / 123 | 98.81% / 91.80% | 100% / 97.45% | 27 of 28 (96%) |

Final Python coverage: AI service 100% lines, 99.73% branches; demo shop 100% and 100%. Cypress (1 spec,
1 test) has passed on every pull request since Sprint 6.

| Sprint | Test cases | Checked by hand | Defects (`bug` issues) |
| --- | --- | --- | --- |
| 1 | 54 planned: 51 automated and passed; TC-FR-14.1c, e checked in the database only; TC-FR-14.1f had no test then | 10-step demo, below | None filed. Fixed in review: unknown service id gave 400 not 404 (#102); a rollback test that could not fail (#103) |
| 2 | 50 designed, all automated | none | #121 toast covered the dock (fixed 29 Oct) |
| 3 | 64 designed: 58 automated, 6 by hand | TC-D36b to f on Grafana Cloud, all Pass ([evidence](evidence/tc-d36/README.md)) | #146 on-call changes not audited (fixed 4 Nov) |
| 4 | 184 designed: 168 automated, 16 by hand | none | #279 OpenTelemetry advisory in the demo shop (fixed 15 Nov) |
| 5 | 73 designed: 41 automated, 32 by hand or from recorded runs | none | #296 stabilisation items, still open |
| 6 | The checks below | k6, accessibility, AI evaluation | none new |

Sprints 1 to 3 closed late (Sprint 1 by 7 days; Sprints 2 and 3 ran in parallel and closed 13 November).
Frontend coverage fell in Sprint 1, as pages arrived with few tests, and rose to 92% by Sprint 4.

## Sprint 1 manual demo

27 October, `b3d7e64`, on a fresh PostgreSQL 16, driven by a Playwright script with a screenshot per step.
All 10 steps passed in Chrome 155 and Firefox 153: the Admin logs in, adds an Engineer and a Viewer,
registers a service with SLA targets, and logs out (the old session no longer works); the Engineer declares
a SEV2 incident, which shows INC-n, OPEN, both due times and its timeline entry, first in the list; the
Viewer sees it but can neither declare one nor open the Users page.

## Performance (k6, #250)

Against NFR-01.1 (board and detail p95 under 2 s with 1,000 incidents) and NFR-01.2 (alert intake p95
under 1 s at 10 alerts/s). Scripts and how to run them: [perf/README.md](../../perf/README.md).

**Local**, Docker Compose, 16 November, `d6e7f95`. 0 failed requests in every run.

| Check | Load | p95 | Result |
| --- | --- | ---: | --- |
| Board, 1,000 incidents | 10 users, 60 s | 52.89 ms | Pass |
| Detail, 1,000 incidents | 10 users, 60 s | 25.03 ms | Pass |
| Board / detail, 1,330 incidents | 10 users, 60 s | 60.14 / 20.51 ms | Pass |
| Alerts joining an open incident | 10 alerts/s, 30 s | 20.39 ms | Pass |
| Alerts opening a new incident | 10 alerts/s, 30 s | 37.88 ms | Pass |

### Deployed run (Render and Supabase)

18 November, commit `2b2e2cf`, from a laptop in India, in a throwaway org. 0 failed requests.

| Check | Load | p95 | Result |
| --- | --- | ---: | --- |
| Alerts opening a new incident | 1 alert/s, 30 s | 3.12 s | **Fail** (target 1 s) |
| Board, 29 incidents | 2 users, 30 s | 709 ms | Pass at low load |
| Detail, 29 incidents | 2 users, 30 s | 806 ms | Pass at low load |

Opening an incident makes many database calls one after another, and each crosses from Render to Supabase,
so the free tier's per-query latency is the likely cause. The 1,000-incident target is unverified on the
deployed app. The larger load tests (20 to 80 users) are in the
[NFR verification report](nfr-verification-report.md#4-performance-and-scalability-testing).

## Accessibility (#251)

20 November, `b68579c`.

- **Edge 158 with axe-core 4.14.1:** 0 colour-contrast violations on Home, Incidents, an incident, Services
  and a public status page, in light and dark themes (10 scans). [Measurements](evidence/a11y/edge-axe-2026-11-20.json),
  [notes](evidence/a11y/README.md).
- **Colours fixed:** the light primary and resolved text were darkened to pass 4.5:1 (sidebar 4.0 to 4.77,
  status subtitle 4.21 to 5.14).
- **Keyboard:** all 26 Home controls in Tab order both ways with a visible focus; the phone menu (17 stops)
  and the Change status dialog trap focus and return it on Escape.
- **Vitest with axe:** no serious or critical structural violations; 460 frontend tests passed.

## AI evaluation (#252)

20 November, `bfa61e4`, `ai-service/ai_evaluation.py`. No live model ran: the Ollama endpoint was
unreachable, so AI-2 and AI-3 are scripted pipeline checks, not model accuracy.

- **AI-2 investigation:** the 5 demo fault scenarios each reached their labelled cause (scripted provider).
- **AI-3 drafting:** summary, status update and postmortem drafts cite only real records; 0 invented ids.
- **AI-4 triage hint:** the real rule-based classifier on 25 labelled incidents: 11 correct (44%).

| Severity | Cases | Correct |
| --- | ---: | ---: |
| SEV1 | 6 | 3 |
| SEV2 | 7 | 2 |
| SEV3 | 6 | 5 |
| SEV4 | 6 | 1 |

## Cypress incident flow (#57)

`incident-flow.cy.ts` runs one full incident on the Compose stack with a real database: members and roles,
a Viewer's limits, acknowledge, every status, a comment after closing, a public update, postmortem review,
a follow-up, Insights and the declare form's validation. It passed on 20 November (`07a877c`, 48 s) and
runs in CI on every pull request.
