# Non-functional testing

Performance, security, accessibility, reliability and AI quality. The full verification of every NFR is in the [NFR testing and verification report](nfr-verification-report.md). The plan behind the tests is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md), per-sprint results in [test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv). The [testing summary](testing-summary.md) has the numbers at a glance.

## 8. Non-functional testing

| Quality | How | Result |
| --- | --- | --- |
| Performance (NFR-01), local | k6, 1,000 seeded incidents, 10 virtual users | Board p95 52.89 ms, detail p95 25.03 ms (target 2 s); alert intake p95 20.39 ms grouping and 37.88 ms new-incident at 10 alerts/s (target 1 s); 0% failures |
| Performance, deployed | k6 against Render and Supabase, 18 Nov 2026 | Board p95 709 ms and detail p95 806 ms pass at 29 incidents; NFR-01.1 at 1,000 deployed incidents remains unverified. Alert intake at 1 alert/s fails the 1 s target (p95 3.12 s) ([report](test-report.md#deployed-low-load-run-render--supabase)) |
| Security | `SecurityMatrixTest`, `OrgIsolationTest`, rate-limit boundary tests, token and webhook tests, the monitor and telemetry address guards (DNS rebinding), Gitleaks secret scan and CodeQL in CI | All pass |
| Accessibility | [GUI testing](gui-testing.md) | WCAG AA contrast met on the audited pages |
| Reliability | Database backup and restore checks (TC-OPS-DBa to j) and demo warm-up checks (TC-OPS-253a to e) in CI; `deploy-check.yml` checks every deploy of `main` | All pass |
| AI quality | `ai_evaluation.py` (#252): AI-2 and AI-3 are scripted pipeline checks; AI-4 runs the real triage rules on 25 labelled cases | AI-4 accuracy 11 / 25 (44%), re-run on 1 Dec 2026; no live-model accuracy is claimed ([report](test-report.md#sprint-6--ai-evaluation-runs-issue-252)) |
