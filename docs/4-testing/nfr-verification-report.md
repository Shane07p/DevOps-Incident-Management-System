# Non-Functional Requirements (NFR) Testing and Verification Report

**Project:** Settle — DevOps Incident Management System (IT314, Group 2)  
**Repository:** `Shane07p/DevOps-Incident-Management-System`   
**Application baseline:** `30fa1d78417d42eb204de71900c7d94c4b110f11` (`main`)  
**Correction, 3 December 2026:** NFR-10.1 is marked verified below. The baseline above predates the backup and restore scripts (`scripts/db-backup.sh`, `scripts/test_db_backup.sh`), which CI runs on every pull request with a real restore (TC-OPS-DBa to j); the [demo-day checklist](../demo-day-checklist.md#database-backup-and-restore) documents the procedure. The totals are updated to match.
**Specification:** [Software Requirements Specification](../1-requirements/srs.md#non-functional-requirements)

---

## 1. Executive Summary

This report evaluates the active NFRs in the SRS using implementation evidence, automated tests, CI checks, browser verification, and performance/load-test results.

### Overall result

The SRS contains 14 parent NFR sections. Eight sub-requirements have been moved, merged, or marked out of scope, leaving **25 active testable sub-requirements across 13 active parent categories**. `NFR-13` has no remaining active sub-requirements.

| Status | Sub-requirements | Percentage | Parent categories |
|---|---:|---:|---:|
| **IMPLEMENTED & VERIFIED** | 18/25 | 72.0% | 8/13 |
| **PARTIALLY IMPLEMENTED / VERIFIED** | 7/25 | 28.0% | 5/13 |
| **NOT IMPLEMENTED** | 0/25 | 0.0% | 0/13 |
| **NOT VERIFIED** | 0/25 | 0.0% | 0/13 |

### Main findings

- Core availability, reliability, security controls, usability, maintainability, auditability, concurrency handling, and live updates have substantial automated test coverage.
- The deployed alert-ingestion probe recorded **3.12 s p95 at only 1 alert/s**, exceeding the `< 1 s` target; the required deployed test at 10 alerts/s has not been run.
- The deployed 1,000-incident performance requirement has not been verified: the deployed test contained only 29 incidents.
- The completed local scalability tests processed **80,000, 160,000, and 320,000 requests** at 20, 40, and 80 VUs respectively, with **0% HTTP failures**. However, the seeded dataset contained only 1,000 incidents and 5 services, so this does not prove the SRS capacity target of 10,000 incidents and 50 services.

---

## 2. Scope and Method

### Environments and system

Testing covered:
- **Local:** Docker Compose, PostgreSQL 16 with pgvector, Spring Boot 4.1 / Java 21, React frontend and Nginx.
- **CI:** GitHub Actions backend, frontend, AI-service, E2E and secret-scanning workflows.
- **Deployed:** Vercel frontend, Render backend, Supabase PostgreSQL, CloudAMQP and UptimeRobot.

The application uses PostgreSQL, Flyway migrations, HikariCP (`DB_POOL_SIZE=10` by default), JWT/PAT authentication, Bucket4j rate limiting, and Server-Sent Events (SSE). The AI service uses FastAPI and Ollama, with a mock provider for offline tests.

### Classification rules

- **IMPLEMENTED & VERIFIED:** Implementation exists and evidence demonstrates the acceptance criteria.
- **PARTIALLY IMPLEMENTED / VERIFIED:** Some implementation or verification exists, but part of the required threshold, environment, or platform remains unproven or has failed.
- **NOT IMPLEMENTED:** The required implementation or documentation artifact is missing.
- **NOT VERIFIED:** Functionality exists, but no sufficient verification evidence was found.

Local results are not treated as proof of requirements that explicitly specify a deployed environment or a larger dataset. For the scalability tests, `docker stats` CPU percentages represent cumulative container CPU usage across cores, not total host CPU utilization. PostgreSQL active-session counts are not treated as direct HikariCP pool metrics. Unchanged before/after row counts are reported as row-count evidence; the workload itself was read-only.

---

## 3. NFR Verification Results

### 3.1 Complete status summary

| NFR ID | Requirement | Status |
|---|---|---|
| `NFR-01.1` | Board and incident detail p95 below 2 s with 1,000 stored incidents on deployed setup | **PARTIAL** |
| `NFR-01.2` | Alert endpoint p95 below 1 s at 10 alerts/s | **PARTIAL** |
| `NFR-02.1` | Clear error when an operation fails or is unavailable | **VERIFIED** |
| `NFR-02.2` | Failed write must never appear successful | **VERIFIED** |
| `NFR-03.1` | One organization supports at least 10 concurrent users, 50 services and 10,000 incidents | **PARTIAL** |
| `NFR-04.1` | Salted password hashes and server-side permission checks | **VERIFIED** |
| `NFR-04.2` | Passwords, API tokens and webhook secrets never appear in logs | **PARTIAL** |
| `NFR-04.3` | Client-server traffic uses HTTPS outside local development | **PARTIAL** |
| `NFR-04.4` | Per-caller rate limits with HTTP 429 and `Retry-After` | **VERIFIED** |
| `NFR-05.1` | A write is successful only after database persistence | **VERIFIED** |
| `NFR-05.2` | Incidents and escalation deadlines survive application restart | **VERIFIED** |
| `NFR-06.1` | Incident list displays severity, status, owner and SLA state | **VERIFIED** |
| `NFR-06.2` | Forms identify invalid fields; severity uses label/symbol as well as colour | **VERIFIED** |
| `NFR-07.1` | Authentication, incidents, notifications and reporting are separate modules | **VERIFIED** |
| `NFR-07.2` | Status, SLA and escalation rules are testable without UI or AI | **VERIFIED** |
| `NFR-08.1` | Timeline and audit entries contain actor and timestamp | **VERIFIED** |
| `NFR-08.2` | Existing entries cannot be overwritten; corrections reference originals | **VERIFIED** |
| `NFR-09.1` | Core workflows work in current desktop Chrome and Firefox | **PARTIAL** |
| `NFR-10.1` | Documented manual backup/restore procedure proven by a restore test | **VERIFIED** |
| `NFR-11.1` | Only one simultaneous initial incident acknowledgement is accepted | **VERIFIED** |
| `NFR-11.2` | Conflicting updates are rejected rather than silently overwriting changes | **VERIFIED** |
| `NFR-12.1` | Self-hosted Ollama AI with configurable timeout; no external AI provider | **PARTIAL** |
| `NFR-12.2` | AI failure or invalid output does not block core functions | **VERIFIED** |
| `NFR-14.1` | Connected boards show saved changes without manual refresh | **VERIFIED** |
| `NFR-14.2` | Connection loss is shown and data refreshes after reconnect | **VERIFIED** |

**Status totals:** 18 verified, 7 partial, 0 not implemented, 0 not verified.

### 3.2 Evidence for verified requirements

The following evidence supports the requirements classified as implemented and verified. The detailed test cases remain available in the linked test files.

| NFR | Verification evidence and result |
|---|---|
| `NFR-02.1`, `NFR-02.2` | `ApiExceptionHandlerTest` verifies structured 400/401/404/409/429/503 errors. `IncidentCreationRollbackTest` verifies failed writes leave no partial incident/timeline rows; `LiveUpdatesTest` verifies rolled-back changes are not broadcast. Frontend tests verify failed requests do not show false success. |
| `NFR-04.1`, `NFR-04.4` | `SecurityMatrixTest`, `OrgIsolationTest` and related tests verify role and organization authorization. `RateLimitTest`, `RateLimitServiceTest` and `PersonalAccessTokenTest` verify per-caller limits, 429 responses and `Retry-After`. |
| `NFR-05.1`, `NFR-05.2` | Transaction rollback and after-commit event tests verify persistence ordering. `EscalationIntegrationTest` and `EscalationWorkerTest` verify persisted overdue escalation tasks resume after restart without duplicate execution. |
| `NFR-06.1`, `NFR-06.2` | `IncidentsPage.test.tsx`, `SlaClock.test.tsx`, form tests and Cypress incident-flow tests verify incident information, field errors and severity labels/symbols. Sprint 6 Edge accessibility audit recorded zero contrast violations across 10 scans. |
| `NFR-07.1`, `NFR-07.2` | `ArchitectureTest` enforces architectural rules. Transition-policy, SLA and escalation unit/property tests run independently of the UI and AI service. PIT mutation testing achieved 96% (27/28 killed). |
| `NFR-08.1`, `NFR-08.2` | Schema and service tests verify actor/timestamp fields. `DatabaseSchemaTest` confirms PostgreSQL rejects update/delete/truncate operations on append-only audit/timeline tables; API tests verify correction links. |
| `NFR-11.1`, `NFR-11.2` | `AcknowledgeRaceTest` verifies one concurrent acknowledgement succeeds and the other receives 409. Additional concurrency tests verify stale updates are rejected without overwriting committed data. |
| `NFR-12.2` | Backend and Python AI robustness tests verify timeouts, unavailable services and malformed outputs fail gracefully and structured responses are validated. |
| `NFR-14.1`, `NFR-14.2` | Backend SSE integration tests and frontend live-update tests verify organization-scoped events, automatic query refresh, outage banners and reconnect behavior. |

### 3.3 Partial and unimplemented requirements

#### `NFR-01.1` — Deployed performance with 1,000 incidents

**Requirement:** Incident board and detail endpoints must achieve p95 below 2 seconds with 1,000 stored incidents on the deployed setup.

- Local Docker Compose test at 1,000 incidents (10 VUs): board p95 **52.89 ms**, detail p95 **25.03 ms**, 0% errors.
- Additional local run at 1,330 incidents: board p95 **60.14 ms**, detail p95 **20.51 ms**, 0% errors.
- Deployed Render/Supabase test: board p95 **709 ms**, detail p95 **806 ms**, 0% errors, but the database contained only **29 incidents**.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** The deployed setup has not been tested with 1,000 incidents. `GET /api/incidents` is unpaginated.

#### `NFR-01.2` — Alert ingestion latency

**Requirement:** `POST /webhooks/alerts` p95 below 1 second at 10 alerts/s.

- Local test at 10 alerts/s: grouping p95 **20.39 ms**, new-incident path p95 **37.88 ms**, 0% failures.
- Deployed test at only 1 alert/s: new-incident path p95 **3.12 s**, 0% failures. The grouping path was not tested on the deployed setup.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** The deployed probe already exceeded the latency ceiling at 1 alert/s. The required deployed 10 alerts/s test has not been executed. The observed latency was associated with sequential database round-trips between Render and Supabase.

#### `NFR-03.1` — Organization capacity

**Requirement:** At least 10 concurrent users, 50 services and 10,000 stored incidents in one organization.

- Local tests ran with 10–80 VUs and 1,000–1,330 incidents.
- The dedicated scalability tenant contained 1,000 incidents and 5 services.
- No benchmark has been run with 50 services and 10,000 incidents.
- `GET /api/incidents` and `GET /api/alerts` are unpaginated; insights aggregation also processes full rows in Java.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** The required dataset size has not been tested. The 20/40/80-VU results below demonstrate concurrency on the smaller test dataset only.

#### `NFR-04.2` — Secret and password log protection

Tests verify that tool, PAT, deployment and telemetry secrets are absent from captured logs. Gitleaks also runs in CI.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** There is no dedicated Logback capture test proving user passwords are absent from logs during login, signup and failed-authentication/exception flows.

#### `NFR-04.3` — HTTPS

The deployed Vercel frontend rewrites API traffic to the HTTPS Render backend. Deployment checks use HTTPS, and telemetry code rejects non-HTTPS targets unless the private-target override is enabled.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** HTTPS relies on the Vercel/Render edge proxies. There is no explicit Spring/Nginx HTTP rejection or HSTS verification test.

#### `NFR-09.1` — Browser compatibility

- Sprint 1 tested 10 login/RBAC/service/incident-declaration steps in Chrome 155 and Firefox 153.
- Sprints 2–6 Cypress E2E ran in Electron/headless Chromium; later manual accessibility and follow-up checks used Edge 158.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** Current desktop Firefox verification for Sprints 2–6 workflows is missing. Current desktop Chrome should also be explicitly recorded rather than inferred from Electron/Edge testing.

#### `NFR-10.1` — Backup and recovery

`scripts/db-backup.sh` backs up the `incident` schema and `scripts/test_db_backup.sh` restores it into a clean PostgreSQL with pgvector and checks every table, the vectors and the triggers (TC-OPS-DBa to j), in CI on every pull request. The procedure is in the [demo-day checklist](../demo-day-checklist.md#database-backup-and-restore).

**Status:** IMPLEMENTED & VERIFIED.

#### `NFR-12.1` — Live self-hosted Ollama

The code supports Ollama and configurable timeouts, and unit tests verify provider configuration. However, the Sprint 6 evaluation recorded that the configured Ollama endpoint was unreachable; no live inference using `OllamaProvider` was performed.

**Status:** PARTIALLY IMPLEMENTED / VERIFIED.  
**Gap:** Run and record an end-to-end test against a live local/containerized Ollama instance, including timeout behavior.

### 3.4 NFR-13 disposition

`NFR-13.1` was merged into Domain Requirement `DR-10.2`; `NFR-13.2` and `NFR-13.3` were moved to [testing-and-workflow.md](testing-and-workflow.md). Therefore, `NFR-13` has no active child requirements in this NFR verification count. CI still runs backend, frontend, AI-service, E2E and secret-scan suites, with a PIT mutation threshold.

---

## 4. Performance and Scalability Testing

### 4.1 Test scope and limitations

The local scalability suite used a dedicated `loadtest-org` tenant containing **1,000 incidents, 5 services, 4 dependency links, 100 alerts, 100 follow-ups and 40 notifications**. It ran read-only GET requests against local Docker Compose.

Each VU completed 200 iterations, with 20 HTTP GET requests per iteration: **4,000 VU requests per VU**.

| Scenario | VUs | Target VU requests | Completed iterations |
|---|---:|---:|---:|
| Test 1 | 20 | 80,000 | 4,000/4,000 |
| Test 2 | 40 | 160,000 | 8,000/8,000 |
| Test 3 | 80 | 320,000 | 16,000/16,000 |

Three setup requests and 80 staggered JWT refresh requests in the 80-VU run are counted in total `http_reqs`, but excluded from the VU workload request count.

### 4.2 Results

| Metric | 20 VUs | 40 VUs | 80 VUs |
|---|---:|---:|---:|
| VU requests | 80,000 | 160,000 | 320,000 |
| Total HTTP requests (incl. setup/refresh) | 80,003 | 160,003 | 320,083 |
| Completed / dropped iterations | 4,000 / 0 | 8,000 / 0 | 16,000 / 0 |
| Duration | 19m 43.6s | 40m 37.0s* | 1h 28m 50.5s |
| HTTP failure rate | 0.00% | 0.00% | 0.00% |
| Throughput | 67.59 req/s | 65.65 req/s | 60.04 req/s |
| Request duration average | 291.18 ms | 603.92 ms | 1,323.68 ms |
| Request duration p95 | 963.57 ms | 1,361.84 ms | 2,777.11 ms |
| Request duration p99 | 1,304.25 ms | 1,822.71 ms | 3,753.57 ms |
| App container RAM max | 806.1 MiB | 895.9 MiB | 918.7 MiB |
| DB container CPU average | 714.69% | 708.46% | 709.89% |
| PostgreSQL active sessions average** | 10.15 | 10.26 | 10.29 |
| PostgreSQL lock waits max | 0 | 0 | 0 |
| Tracked DB row counts | Unchanged | Unchanged | Unchanged |

\* The 40-VU run included a 185.4-second monitoring/host pause; its reported wall-clock duration includes that pause.  
\** Active-session measurements include the periodic monitoring query and are not direct HikariCP pool metrics. Docker CPU percentages are cumulative across cores, not total host CPU utilization.

The earlier 80-VU attempt was stopped by its 45-minute maximum duration at 188,140 of 320,000 requests. It is superseded by the final 80-VU run, which used a 120-minute maximum duration and staggered JWT refresh and completed all requests.

### 4.3 Endpoint latency at 80 VUs

| Endpoint | Workload share | Average | p95 |
|---|---:|---:|---:|
| `GET /api/incidents` | 5% | 1,219.56 ms | 2,546.68 ms |
| `GET /api/incidents/{id}` | 30% | 1,171.34 ms | 2,503.68 ms |
| Incident follow-ups | 5% | 1,165.61 ms | 2,501.10 ms |
| `GET /api/incidents/search` | 20% | **1,920.41 ms** | **3,384.12 ms** |
| Insights | 10% | 1,204.95 ms | 2,537.68 ms |
| Services list | 5% | 1,156.77 ms | 2,478.18 ms |
| Service blast radius | 5% | 1,163.28 ms | 2,499.74 ms |
| Alerts inbox | 10% | 1,166.19 ms | 2,492.35 ms |
| Notifications | 5% | 1,157.20 ms | 2,467.63 ms |
| Follow-ups list | 5% | 1,159.32 ms | 2,473.66 ms |

### 4.4 Observations and interpretation

1. **Database is the likely concurrency bottleneck.** Throughput did not increase as VUs increased (67.59 to 60.04 req/s), while average request duration rose from 291 ms to 1,324 ms. The database container showed high multi-core CPU use and around 10 active PostgreSQL sessions. Direct HikariCP pool queue metrics were unavailable, so pool saturation is not claimed as directly measured.
2. **Incident search is the slowest endpoint.** At 80 VUs, search p95 reached 3.38 seconds despite the GIN indexes. Search query cost should be investigated.
3. **Read-only run integrity.** The VU workload used GET requests only. Across all three runs (560,000 VU requests), HTTP failures were 0%, PostgreSQL lock waits were zero, and tracked table row counts were unchanged before and after each run.

**Important limitation:** These tests demonstrate behavior at 20, 40 and 80 VUs on a 1,000-incident / 5-service local dataset. They do **not** establish compliance with the SRS requirement for 10,000 incidents and 50 services, nor do they replace the deployed performance checks in `NFR-01`.

---

## 5. Outstanding Gaps and Prioritized Actions

| Priority | NFR | Gap | Recommended action |
|---|---|---|---|
| **P0** | `NFR-01.2` | Deployed alert endpoint p95 was 3.12 s at 1 alert/s; 10 alerts/s not tested | Investigate remote database round-trips; tune alert creation and run deployed grouping and creation tests at the required 10 alerts/s. |
| **P1** | `NFR-01.1`, `NFR-03.1` | Deployed 1,000-incident test and 50-service/10,000-incident capacity test are missing; incident/alert lists are unpaginated; search is slow | Add pagination to incident and alert lists, optimize full-text search, seed the required dataset and repeat local/deployed benchmarks. |
| **P1** | `NFR-09.1` | Current desktop Firefox verification missing for Sprints 2–6 | Run the core workflow checklist in current desktop Chrome and Firefox and record browser versions and results. |
| **P2** | `NFR-12.1` | No live Ollama inference/timeout verification | Run the AI service with a live Ollama instance and record inference and timeout results. |
| **P2** | `NFR-04.2`, `NFR-04.3` | No explicit password-log masking test or HSTS verification | Add Logback tests for login/signup passwords and verify deployed HTTPS/HSTS response headers. |

---

## 6. Conclusion

The system has verified **18 of 25 active NFR sub-requirements (72%)**. The other **7 (28%) are partially implemented/verified**. Automated evidence is strongest for reliability, access control, rate limiting, concurrency handling, audit immutability, modularity and live updates.

The local scalability suite completed 560,000 read requests across 20, 40 and 80 VUs with zero HTTP failures. It also identified increasing latency under concurrency, particularly for incident search, and suggests database-side work is needed. These results apply only to the tested 1,000-incident / 5-service dataset.

The project should not claim full NFR compliance until deployed alert latency is addressed and tested at 10 alerts/s, the required 1,000-incident deployed and 10,000-incident/50-service capacity tests are run, and current desktop Firefox compatibility is verified.

---

## 7. Evidence and References

### Requirements and test documentation
- [SRS](../1-requirements/srs.md)
- [Test plan](test-plan.md)
- [Test cases](test-cases.md)
- [Testing and workflow](testing-and-workflow.md)
- [Traceability matrix](traceability.csv)
- [Overall test report](test-report.md)

### Performance artifacts
- Existing NFR-01 k6 suite: [Performance README](../../perf/README.md), `perf/nfr-01-1-incidents.js`, `perf/nfr-01-2-alerts.js`, `perf/seed_1000_incidents.sql`.
- Local scalability harness: `perf/scalability-load.js`, `perf/seed_scalability_org.sql`, `perf/run-scalability.ps1`.
- Raw results are stored locally under `perf/results/run-20261202-005049/` and `perf/results/run-20261202-033803/` and are gitignored.

### Key implementation and test evidence
- **Security/rate limiting:** `SecurityConfig.java`, `SecurityMatrixTest.java`, `RateLimitService.java`, `RateLimitTest.java`, `PersonalAccessTokenTest.java`.
- **Availability/reliability/concurrency:** `ApiExceptionHandlerTest.java`, `IncidentCreationRollbackTest.java`, `EscalationIntegrationTest.java`, `AcknowledgeRaceTest.java`.
- **Audit/live updates:** `DatabaseSchemaTest.java`, `IncidentControllerTest.java`, `LiveUpdatesTest.java`, `EventStreamServiceTest.java`.
- **Maintainability/AI:** `ArchitectureTest.java`, `TransitionPolicyTest.java`, `SlaTest.java`, `TriageHintServiceTest.java`, `ai-service/tests/test_main.py`, `ai-service/tests/test_agent_robustness.py`.
- **Frontend/CI:** `IncidentsPage.test.tsx`, `LiveUpdates.test.tsx`, `incident-flow.cy.ts`, `.github/workflows/ci.yml`, `.github/workflows/deploy-check.yml`.
