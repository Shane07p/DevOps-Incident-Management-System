# Sprints

What each sprint set out to do, what was built, by whom, and how it was checked. The roadmap and
the Sprint 1 record are in [sprint-plan.md](../sprint-plan.md); who built what is also in the
[implementation plan](../implementation-plan.md).

Milestone issues, merge dates and contributor totals were checked against GitHub on 2 December 2026.
Test-case counts are from the corresponding sections of the [generated spreadsheet](../../4-testing/test-cases.csv).

| Sprint | Goal | Issues done | Pull requests | Test cases |
| --- | --- | --- | ---: | ---: |
| [Sprint 1](sprint-1.md) | A logged-in user can register a service and create an incident. | 12 of 13 | 10 | 83 |
| [Sprint 2](sprint-2.md) | Alerts come in from monitoring tools, are deduplicated and grouped into incidents, and reach the on-call person. | 17 of 17 | 18 | 51 |
| [Sprint 3](sprint-3.md) | Engineers respond to an incident from start to finish, and unacknowledged incidents escalate. | 15 of 15 | 19 | 72 |
| [Sprint 4](sprint-4.md) | Many organizations use one deployment, and an incident shows the context needed to fix it: deploys, logs, metrics, runbooks, similar past incidents. | 26 of 26 | 32 | 202 |
| [Sprint 5](sprint-5.md) | Close the loop after an incident (postmortems, follow-ups, insights) and add the AI features that act on a live incident. | 11 of 11 | 12 | 73 |
| [Sprint 6](sprint-6.md) | Harden for the demo: end-to-end, performance and accessibility testing, AI evaluation, free-tier readiness, and the redesign. | 10 of 11 | 11 | See the sprint |

At the time of the audit, 175 pull requests had merged. The six sprint tables cite 101 distinct PRs.
The other 74 cover post-sprint work, foundations, tooling, documentation, dependency updates and review fixes.

## After Sprint 6

Stabilisation before the submission: review fixes, CI quality gates, and two features that had
no sprint issue (Google and GitHub sign-in, D50; the organization-wide follow-ups page).

- **Merged:** [#301](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/301) Python coverage gates; [#303](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/303) package rename, database backups and review fixes; [#315](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/315) email notifications (#314), Profile, service-map and telemetry changes.
- **Open:** [#254](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/254) demo script and data (Shane); [#296](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/296) monitor, outbox and on-call fixes (Manush); [#297](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/297) remaining testing work (Utsav D), including [#302](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/302) for the test report; [#317](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/317) metrics, review fixes and documentation.

The entities added after Sprint 6: Google and GitHub sign-in (`UserIdentity`, `OAuthTicket`, D50, #298) and the record of each notification email (`EmailDelivery`, D47, #315).

![Class diagram of the entities added after Sprint 6](../../2-design/diagrams/class/after-sprint-6-classes.svg)

## Pull requests outside the sprint issues

These tables list the other merged work, with post-sprint releases above. "Related to" names the issue a pull request supports where the repository records that connection.

### Foundations and scaffold

| Pull request | Author | Merged | Title | Related to |
| --- | --- | --- | --- | --- |
| [#1](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/1) | Shane07p (Shane) | 2026-09-22 | Scaffold backend, frontend, database, and CI/CD | – |
| [#13](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/13) | Shane07p (Shane) | 2026-10-11 | Add backend foundations | – |
| [#14](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/14) | Shane07p (Shane) | 2026-10-12 | Keep our tables in their own database schema | – |
| [#18](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/18) | ShlokDiwan (Shlok) | 2026-10-14 | feat: add incident database migrations and opt-in dev seed | – |
| [#19](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/19) | 202401014 (Manan) | 2026-10-14 | feat(frontend): add shared UI components | – |
| [#21](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/21) | Himanshu202401063 (Himanshu) | 2026-10-14 | Himanshu202401063 patch 1 | – |
| [#22](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/22) | Shane07p (Shane) | 2026-10-14 | feat(auth): add JWT login | – |
| [#41](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/41) | bhakti2406 (Bhakti) | 2026-10-14 | Add API client and Zod response schemas | – |
| [#44](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/44) | Shane07p (Shane) | 2026-10-14 | refactor: organise the backend into feature and layer folders, and add Lombok | – |

### Features

| Pull request | Author | Merged | Title | Related to |
| --- | --- | --- | --- | --- |
| [#262](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/262) | Shane07p (Shane) | 2026-11-12 | Protect demo shop control endpoints with a bearer token | #88 (supporting) |
| [#298](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/298) | Shane07p (Shane) | 2026-11-18 | feat(auth): sign in with Google and GitHub (D50) | – |

### Fixes

| Pull request | Author | Merged | Title | Related to |
| --- | --- | --- | --- | --- |
| [#39](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/39) | Shane07p (Shane) | 2026-10-14 | Wire form fields for screen readers and allow class overrides | – |
| [#45](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/45) | Shane07p (Shane) | 2026-10-14 | fix(docker): copy lombok.config into the backend image build | – |
| [#104](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/104) | Shane07p (Shane) | 2026-10-19 | chore(audit): keep only the Sprint 1 audit actions, and mark TC-FR-13b automated | #47 |
| [#139](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/139) | Shane07p (Shane) | 2026-10-29 | fix: four review bugs, plus cleanups from the design review | – |
| [#143](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/143) | Shane07p (Shane) | 2026-10-29 | Keep toasts above the dock | – |
| [#263](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/263) | Shane07p (Shane) | 2026-11-12 | fixes | #172 / #155 |
| [#273](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/273) | Shane07p (Shane) | 2026-11-13 | fix(demo-shop): push metrics once a minute, gzipped, and accept Grafana's header as pasted | #88 (supporting) |

### CI and tooling

| Pull request | Author | Merged | Title | Related to |
| --- | --- | --- | --- | --- |
| [#12](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/12) | Shane07p (Shane) | 2026-10-11 | Limit the workflow token to read-only | – |
| [#15](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/15) | Shane07p (Shane) | 2026-10-12 | Remove the CD workflow | – |
| [#16](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/16) | Shane07p (Shane) | 2026-10-12 | Connect Vercel to the backend and document the setup | – |
| [#26](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/26) | Shane07p (Shane) | 2026-10-14 | ci: add weekly Dependabot version updates | – |
| [#60](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/60) | Shane07p (Shane) | 2026-10-16 | chore: add issue and pull request templates | – |
| [#67](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/67) | Shane07p (Shane) | 2026-10-17 | ci: measure coverage with JaCoCo and Vitest, and comment it on PRs | – |
| [#127](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/127) | Shane07p (Shane) | 2026-10-28 | ci: Dependabot monthly, and add demo-shop | – |
| [#141](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/141) | Shane07p (Shane) | 2026-10-29 | ci: stop failing pull requests on AI co-author lines | – |
| [#291](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/291) | Shane07p (Shane) | 2026-11-17 | ci: check that each deploy of main is live and healthy | – |
| [#292](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/292) | Shane07p (Shane) | 2026-11-17 | ci: secret scan, property-based tests, coverage floors and mutation testing | – |

### Documents and planning

| Pull request | Author | Merged | Title | Related to |
| --- | --- | --- | --- | --- |
| [#3](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/3) | bhakti2406 (Bhakti) | 2026-10-04 | docs: add sprint plan | – |
| [#5](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/5) | Shane07p (Shane) | 2026-10-04 | Split stories and sprint planning out of the design pack | – |
| [#6](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/6) | ShlokDiwan (Shlok) | 2026-10-07 | Added the epics-and-conflicts.md | – |
| [#10](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/10) | Shane07p (Shane) | 2026-10-11 | Add the Sprint 1 implementation plan | – |
| [#11](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/11) | Shane07p (Shane) | 2026-10-11 | Record the Sprint 1 decisions | – |
| [#17](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/17) | Shane07p (Shane) | 2026-10-12 | Update the team roles, AI/ML roadmap, and docs | – |
| [#23](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/23) | Shane07p (Shane) | 2026-10-14 | docs: revise the requirements baseline | – |
| [#24](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/24) | Shane07p (Shane) | 2026-10-14 | docs: add the user stories | – |
| [#46](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/46) | Shane07p (Shane) | 2026-10-16 | docs: add the feature list and AI roadmap, and remove duplicated and stale content | – |
| [#65](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/65) | Shane07p (Shane) | 2026-10-17 | docs: add the HLD v3 and record D41-D43 | – |
| [#66](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/66) | Shane07p (Shane) | 2026-10-17 | docs: implementation plan for Sprints 1 to 3, and the testing docs | – |
| [#101](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/101) | Shane07p (Shane) | 2026-10-19 | docs: agent and PR rules (no forks, latest main, labels), and a shorter PR checklist | – |
| [#136](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/136) | Shane07p (Shane) | 2026-10-29 | docs: split AGENTS.md per area, and check its rules in the build | – |
| [#173](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/173) | Shane07p (Shane) | 2026-10-31 | docs: one GitHub account per person, committing with its email | – |
| [#188](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/188) | Shane07p (Shane) | 2026-11-02 | docs: HLD v4 (RabbitMQ for email and AI jobs, live updates without Redis) and stale docs | – |
| [#189](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/189) | Shane07p (Shane) | 2026-11-02 | docs: record D35, D36, and D39 (Grafana checks, Down and Degraded, incident roles) | – |
| [#190](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/190) | bhakti2406 (Bhakti) | 2026-11-02 | Fix README high-precision wording | #161 |
| [#192](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/192) | Shane07p (Shane) | 2026-11-02 | docs: HLD image with a white background | – |
| [#193](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/193) | Shane07p (Shane) | 2026-11-02 | docs: use the GitHub CLI and check CI before a PR is ready | – |
| [#196](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/196) | Shane07p (Shane) | 2026-11-02 | docs: design for organizations and sign-up (D48) | #197 / #198 |
| [#223](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/223) | Shane07p (Shane) | 2026-11-10 | docs: lifecycle folders for the viva, an index, lessons, and a docs check | – |
| [#268](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/268) | Shane07p (Shane) | 2026-11-15 | docs(lessons): review lessons from 13 Nov | – |

### Dependency updates

| Pull request | Author | Merged | Title | Related to |
| --- | --- | --- | --- | --- |
| [#9](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/9) | dependabot (bot) | 2026-10-11 | chore(deps-dev): bump source-map-js from 1.2.1 to 1.2.2 in /frontend | – |
| [#25](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/25) | dependabot (bot) | 2026-10-14 | chore(deps-dev): bump pytest from 8.3.5 to 9.0.3 in /ai-service in the pip group across 1 directory | – |
| [#28](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/28) | dependabot (bot) | 2026-10-14 | chore(deps): bump actions/setup-node from 4 to 7 | – |
| [#29](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/29) | dependabot (bot) | 2026-10-14 | chore(deps): bump org.apache.maven:apache-maven from 3.9.16 to 3.10.0 in /backend in the backend group | – |
| [#30](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/30) | dependabot (bot) | 2026-10-14 | chore(deps): bump actions/setup-java from 4 to 6 | – |
| [#31](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/31) | dependabot (bot) | 2026-10-14 | chore(deps): bump actions/checkout from 4 to 7 | – |
| [#32](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/32) | dependabot (bot) | 2026-10-14 | chore(deps): bump the ai-service group in /ai-service with 3 updates | – |
| [#33](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/33) | dependabot (bot) | 2026-10-14 | chore(deps): bump actions/setup-python from 5 to 7 | – |
| [#34](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/34) | dependabot (bot) | 2026-10-14 | chore(deps): bump actions/upload-artifact from 4 to 7 | – |
| [#35](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/35) | dependabot (bot) | 2026-10-14 | chore(deps): bump the frontend group across 1 directory with 7 updates | – |
| [#37](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/37) | dependabot (bot) | 2026-10-14 | chore(deps-dev): bump jsdom from 29.1.1 to 30.1.2 in /frontend | – |
| [#94](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/94) | dependabot (bot) | 2026-10-26 | chore(deps): bump fastapi from 0.143.0 to 0.147.0 in /ai-service in the ai-service group across 1 directory | – |
| [#113](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/113) | dependabot (bot) | 2026-10-28 | chore(deps): bump the backend group across 1 directory with 3 updates | – |
| [#116](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/116) | dependabot (bot) | 2026-10-26 | chore(deps-dev): bump pytest from 8.4.2 to 9.0.3 in /demo-shop in the pip group across 1 directory | – |
| [#117](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/117) | dependabot (bot) | 2026-10-26 | chore(deps): bump zod from 4.6.5 to 4.6.7 in /frontend | – |
| [#118](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/118) | dependabot (bot) | 2026-10-26 | chore(deps-dev): bump undici from 8.11.2 to 8.12.3 in /frontend | – |
| [#119](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/119) | dependabot (bot) | 2026-10-28 | chore(deps): bump the frontend group across 1 directory with 11 updates | – |
| [#128](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/128) | dependabot (bot) | 2026-10-28 | chore(deps-dev): bump qs from 6.16.0 to 6.17.0 in /frontend | – |
| [#137](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/137) | dependabot (bot) | 2026-10-29 | chore(deps-dev): bump systeminformation from 5.33.13 to 5.33.18 in /frontend | – |
| [#255](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/255) | Shane07p (Shane) | 2026-11-12 | fix(deps): bump fastmcp from 2.14.7 to 3.4.11 (Dependabot alerts 11 to 16) | #162 (supporting) |
| [#279](https://github.com/Shane07p/DevOps-Incident-Management-System/pull/279) | Shane07p (Shane) | 2026-11-15 | fix(demo-shop): OpenTelemetry 1.45.2 for GHSA-mf5v-w3w3-f6cg | #76 (supporting) |
