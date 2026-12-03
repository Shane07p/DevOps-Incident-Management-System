# Requirements not completed

What the [requirements](srs.md) ask for that Settle does not do, or does only in part, and why. Checked
against the code on 3 December 2026 (PR #317 at `886d706`): each row names what exists in the code, so the
gap can be seen there. Requirements that are built but not yet proven by a test are listed separately, in
section 3. The requirement-to-test map is [traceability.csv](../4-testing/traceability.csv).

## 1. Functional requirements not built, or built in part

| Requirement | Priority | What exists | What is missing | Why |
| --- | --- | --- | --- | --- |
| FR-02.3 Record where each incident came from: an alert, a manual report, or a customer report | Must | An incident opened by an alert keeps the alert's source and correlation key (`Incident.correlationSource`); a declared incident has none | A "customer report" origin. The declare form (`CreateIncidentRequest`) has no source field, so a customer report and a team member's report look the same | Customer reports were never routed into Settle; there is no customer-facing intake |
| FR-05.2 Reassign to a team | Could | Reassigning to a person, with the change recorded (FR-05.2, FR-05.3) | Teams. There is no team entity (architecture.md, "Team and membership: not built") | Team ownership stayed an open decision (D19) |
| FR-07.2 Email, as one external channel | Could | Email for every in-app notification, for orgs listed in `MAIL_ALLOWED_ORGS` (D47) | SMS, phone calls and chat webhooks; a per-person switch to turn email off; email for orgs not on the list | Email was the one channel selected. Addresses are not verified (see section 2), so email is limited to listed orgs |
| FR-07.9 Failed deliveries visible for retry | Could | A failed email is recorded as FAILED in `email_delivery` and moved to the `settle.email.failed` queue | A screen or action to retry it. Requeuing by hand is rejected again, by design | Not selected (traceability: "Optional - not selected") |
| FR-12.2 Filter by date, severity, status, team and service | Must | The incident list filters by text, service, severity, status, and "Assigned to me" / History, kept in the URL; Insights picks 7, 30 or 90 days | A date-range filter on the incident list, and a team filter (no teams, as above) | The board was built around open work; history is searched on the History page instead |
| FR-15.3 Automatic rotations and temporary overrides | Could | Shifts entered by hand per service, with a fallback contact | Rotations and overrides | Deferred: hand-entered shifts cover the demo |
| FR-16.5 SLA pauses and business-hours calendars | Could | Clocks count continuously, nights and weekends included (FR-16.4) | Pauses and calendars | Deferred until their rules are agreed (C6) |
| FR-20.2 DORA metrics (deployment frequency, lead time, change failure rate, time to restore) | Should | Deploys are recorded per service and linked to incidents (FR-20.1); Insights shows response and resolution times | The four DORA reports | Not selected (traceability: "Optional - not selected") |
| FR-20.3 Missing DORA input shown as unavailable | Should | Insights already shows "No data yet" instead of 0 for missing values | Applies to the DORA reports, which are not built | As FR-20.2 |

## 2. Features described in the design but not built

| Feature | Where it was described | State in the code |
| --- | --- | --- |
| Notifications for mentions | features.md ("assignments, escalations, and mentions") | `NotificationKind` has PAGE, REASSIGNMENT, ROLE_ASSIGNMENT and SYSTEM only; comments are not scanned for names |
| Notifications when an incident is resolved, or when someone becomes Lead by acknowledging | Frontend review, 1 December 2026 | Not built; the timeline records both |
| Changing your email address, and resetting a forgotten password | D51 | The Profile page changes only the name and the password: both features need a verification email |
| Verified email addresses | D47 | Nobody proves they own the address they sign up with; this is why email is limited to `MAIL_ALLOWED_ORGS` |
| Linking related incidents across services | object-design.md §7 | Incidents group only by an explicit correlation key, within one service, even when the service map shows a dependency |
| A setup checklist for a new organization, SLA presets, and a "Send test notification" button | Frontend review, 1 December 2026 | Not built |
| Other uptime check types: a keyword on the page, ping or TCP, and SSL-certificate expiry | features.md (Sprint 2) | `UptimeMonitor` checks one URL for an expected HTTP status (`url`, `expectedStatus`) and nothing else |
| Service map links derived from traces, with traffic, errors and latency on each link | sprint-plan.md (Sprint 5), features.md | Links are the dependencies an Admin enters (`ServiceDependency`); nodes show health, links carry no measurements |
| `OutboxStatus.FAILED` | object-design.md §7 | Defined but never set; an event the broker refuses stays PENDING and is retried |

## 3. Built, but not yet proven by a test

These work in the application, but their test is missing or covers only part of the requirement.

| Requirement | What the tests cover | What is not covered |
| --- | --- | --- |
| FR-07.5 Exhausted escalation notifies the fallback once and leaves the incident open | The fallback gets one notification, one timeline entry and one outbox event; the incident stays OPEN (`EscalationIntegrationTest`) | Acknowledging the incident after escalation is exhausted |
| FR-07.8 Notification attempts, failures and escalation events are recorded | A notification rolls back with the change that caused it (`NotificationTest`); email outcomes are rows in `email_delivery` (`EmailDeliveryTest`) | The relay's operational log when RabbitMQ refuses an event |
| FR-09.1 Comments, findings and updates | Two comments at once, and the 5,000-character limit (`CommentConcurrencyTest`) | A comment sent while someone changes the status |
| FR-14.1 Services, owners, criticality and targets | Create, update, targets and duplicate names through the API; equal targets, a zero target and an unknown criticality in the database (`DatabaseSchemaTest`) | The same three boundary cases through the API (TC-FR-14.1c, e, f) |

## 4. Non-functional requirements not met or not measured

| Requirement | Result |
| --- | --- |
| NFR-01.2 Alert endpoint under 1 s at p95, at 10 alerts per second | Met locally (p95 20 to 38 ms). **Not met on the deployed free tier:** p95 3.12 s against Render and Supabase on 18 November 2026 ([test report](../4-testing/test-report.md#deployed-low-load-run-render--supabase)). The board and incident page met their 2 s target there |
| NFR-03.1 One org with 10 concurrent users, 50 services and 10,000 incidents | Not measured at that size. The load tests used 1,000 seeded incidents and 10 virtual users |
| AI triage hint quality | Not a stated NFR, but recorded: the rule-based hint matched 11 of 25 labelled incidents (44%); no live-model accuracy is claimed ([test report](../4-testing/test-report.md#sprint-6--ai-evaluation-runs-issue-252)) |

## 5. Work left unfinished at submission

| Issue | Owner | State | Not done |
| --- | --- | --- | --- |
| [#296](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/296) | Manush | Open | Part 4: the outbox relay still logs a warning on every pass while RabbitMQ refuses an event. Part 5: the on-call schedule has no version, so two Admins saving the same schedule at once can overwrite each other (lost update). Parts 2 and 3: the manual test of the deployed app and the traceability update. Part 1 (monitors check the address they connect to) is done |
| [#297](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/297) | Utsav D | Closed | The manual test of the org and admin pages, and API fuzzing. Python coverage gates (PR #301) and the test report (PR #302) are done |
| [#254](https://github.com/Shane07p/DevOps-Incident-Management-System/issues/254) | Shane | Closed | The demo data was set up by hand in the deployed org, not loaded by one command. The script is [demo-script.md](../demo-script.md); its rehearsal table is filled in after the rehearsal |
