# User Stories: DevOps Incident Management System

**Group 2** | Requirements and Process Modeling

## Format

Each story follows this structure:

- **Story:** As a `<stakeholder>`, I want `<goal>`, so that `<benefit>`.
- **Priority:** Must / Should / Could (MoSCoW, provisional)
- **Traces to:** related FR / NFR / DR IDs
- **Status:** Built, or Built in part, checked against the code on 3 December 2026
- **Acceptance criteria:** Given / When / Then conditions, each mapping to a future test case

## Summary

The status column and the corrected wording come from Himanshu's user-story and use-case review
(1 December 2026), each finding checked against the code. Roles follow D39: the Lead is the assignee and
replaces the Incident Commander; Comms and Ops are the other incident roles; there is no Scribe.

| ID | Stakeholder | Story | Priority | Traces to | Status |
|---|---|---|---|---|---|
| US-01 | Platform Admin | Manage users and roles | Must | FR-01, DR-02.3, NFR-04.1 | Built |
| US-02 | Platform Admin | Register monitoring tools | Must | FR-03.1, FR-22, NFR-04.2 | Built |
| US-03 | On-Call Engineer | Create incident manually | Must | FR-02 | Built |
| US-04 | On-Call Engineer | Handle duplicate and related alerts | Must | FR-03.2 to FR-03.4, DR-08 | Built |
| US-05 | Service Owner | Register a service | Must | FR-14 | Built |
| US-06 | Service Owner | Set on-call schedule | Must | FR-05.1, FR-15 | Built |
| US-07 | Service Owner | Escalate unacknowledged incidents | Must | FR-07, DR-09 | Built |
| US-08 | On-Call Engineer | Acknowledge incident | Must | FR-06, FR-07.4, FR-16.2, NFR-11 | Built |
| US-09 | Incident Lead | Reassign and assign roles | Must | FR-05.2, FR-05.3, DR-02 | Built |
| US-10 | Incident Lead | Update status and severity | Must | FR-04, FR-06, DR-03 | Built |
| US-11 | Responder | Maintain incident timeline | Must | FR-08, FR-09 | Built |
| US-12 | Service Owner | Track SLAs | Must | FR-16, DR-04 | Built |
| US-13 | On-Call Engineer | Resolve incident | Must | FR-10, DR-11 | Built |
| US-14 | Incident Lead | Write postmortem | Must | FR-11, DR-06 | Built |
| US-15 | On-Call Engineer | Search past incidents | Must | FR-17 | Built |
| US-16 | Engineering Manager | View dashboard | Must | FR-12, DR-07.2 | Built in part |
| US-17 | Compliance / Audit | View audit log | Must | FR-13 | Built |
| US-18 | On-Call Engineer | AI investigation help | Should | FR-18, FR-19, DR-10.2 | Built |
| US-19 | Engineering Manager | Deployment tracking and DORA | Should | FR-20 | Built in part |
| US-20 | Communications Lead | Publish customer updates | Could | FR-21 | Built |
| US-25 | On-Call Engineer | Personal access tokens for AI tools | Should | FR-23, NFR-04 | Built |
| US-26 | On-Call Engineer | Service map and blast radius | Should | FR-14.2, FR-24 | Built |
| US-27 | On-Call Engineer | Runbooks on the incident | Should | FR-25 | Built |
| US-28 | On-Call Engineer | Search a service's logs | Should | FR-26 | Built |
| US-29 | Service Owner | Metrics dashboards | Should | FR-27, FR-09.3 | Built |
| US-30 | On-Call Engineer | Ask an AI assistant through MCP | Should | FR-28, FR-18, DR-10.2 | Built |
| US-31 | New user | Sign up and create an org | Must | FR-01.4 to FR-01.6, D48 | Built |

**Totals:** 18 Must, 8 Should, 1 Could; 25 built, 2 built in part (US-16, US-19). US-21 to US-24 are proposals in
[epics-and-conflicts.md](epics-and-conflicts.md) and are not stories yet.

---

## US-01: Manage users and roles

**Story:** As a **Platform Admin**, I want to manage users, roles, and permissions, so that people only see and do what they're allowed to.

**Priority:** Must
**Traces to:** FR-01, DR-02.3, NFR-04.1
**Status:** Built

**Acceptance criteria:**
- Given I create a user with a role, then they can log in and access only what that role allows.
- Given a user attempts an action without permission, then the server rejects it.
- Given a user is the Lead, Comms or Ops on an incident, then they do not gain admin permissions.
- Then role and permission changes are recorded in the audit log.

---

## US-02: Register monitoring tools

**Story:** As a **Platform Admin**, I want to register monitoring tools that detect problems in our services, so that their alerts create incidents and only trusted tools can send alerts.

**Priority:** Must (health checks too: D29)
**Traces to:** FR-03.1, FR-22, NFR-04.2
**Status:** Built

**Acceptance criteria:**
- Given I register a tool, then a token is generated and shown once.
- Given an alert with a valid token and required fields, then it is accepted.
- Given an invalid or revoked token, or missing fields, then it is rejected and nothing is created.
- Then tokens never appear in logs.
- Given a health check fails a configured number of times, then an alert is raised; on recovery, the alert is updated and the incident stays open.

---

## US-03: Create incident manually

**Story:** As an **On-Call Engineer**, I want to create an incident manually, so that problems reported by people are also tracked.

**Priority:** Must
**Traces to:** FR-02
**Status:** Built

**Acceptance criteria:**
- Given I submit title, description, service, and severity, then an incident is created with a unique ID, reporter, time, and status OPEN.
- Given a required field is missing, then the form shows which one and nothing is created.

---

## US-04: Handle duplicate and related alerts

**Story:** As an **On-Call Engineer**, I want repeated alerts to create nothing new and related alerts grouped, so that one problem appears as one incident.

**Priority:** Must
**Traces to:** FR-03.2 to FR-03.4, DR-08
**Status:** Built

**Acceptance criteria:**
- Given the same event (same source and event id, same content) arrives again, then the earlier result is returned and nothing new is created.
- Given the same event id arrives with different content, then it is refused as a conflict.
- Given an alert has the same source, service and correlation key as an active incident, then it is linked and added to the timeline. A shared service alone is not a match.
- Then linking never resets the incident's creation time or SLA clocks.
- Given no match, then a new incident is created.

---

## US-05: Register a service

**Story:** As a **Service Owner**, I want to register my service with its owner, criticality, and targets, so that incidents are handled according to its importance.

**Priority:** Must
**Traces to:** FR-14
**Status:** Built

**Acceptance criteria:**
- Given I add a service with owner, criticality, and response/resolution targets per severity, then it can be selected for incidents.
- Given I update targets, then the change is recorded in the audit log, applies to new incidents, and existing incidents keep the targets copied when they were created.

---

## US-06: Set on-call schedule

**Story:** As a **Service Owner**, I want to set my service's on-call schedule, so that new incidents are auto-assigned to the right responder.

**Priority:** Must
**Traces to:** FR-05.1, FR-15
**Status:** Built

**Acceptance criteria:**
- Given I assign responders to time slots, then slots use the project time zone.
- Given an incident is created, then it is assigned to the responder scheduled at creation time and they are notified in-app.
- Given no one is scheduled, then it is assigned to the fallback contact.
- Then the assignment is recorded in the timeline.

---

## US-07: Escalate unacknowledged incidents

**Story:** As a **Service Owner**, I want unacknowledged incidents to escalate, so that no incident is ignored.

**Priority:** Must
**Traces to:** FR-07, DR-09
**Status:** Built

**Acceptance criteria:**
- Given an OPEN, unacknowledged incident passes its deadline, then the next level is notified.
- Given all levels are exhausted, then the fallback is notified and the incident stays OPEN.
- Given the application restarts, then stored deadlines are re-checked and overdue incidents escalate once.
- Then every notification and escalation is recorded in the timeline.

---

## US-08: Acknowledge incident

**Story:** As an **On-Call Engineer**, I want to acknowledge an incident, so that others know I've taken responsibility and escalation stops.

**Priority:** Must
**Traces to:** FR-06, FR-07.4, FR-16.2, NFR-11
**Status:** Built

**Acceptance criteria:**
- Given an OPEN incident, when I acknowledge, then it becomes ACKNOWLEDGED with my name and time.
- Then the response clock stops and pending escalations are cancelled.
- Given two users acknowledge at once, then only one is accepted and the other sees a conflict message.

---

## US-09: Reassign and assign roles

**Story:** As an **Incident Lead**, I want to reassign the incident and give out the Comms and Ops roles, so that the right people are working on it.

**Priority:** Must
**Traces to:** FR-05.2 to FR-05.5, DR-02, D39
**Status:** Built

**Acceptance criteria:**
- Given E1 is the Lead, when an authorized responder reassigns the incident to E2, then E2 becomes the Lead and is notified, the timeline records from whom, to whom, by whom and when, and the SLA deadlines stay unchanged.
- Given I give or transfer Comms or Ops, then it is recorded in the timeline.
- Given one person holds more than one role on a SEV1 or SEV2, then a warning is shown and the assignment is still allowed.

---

## US-10: Update status and severity

**Story:** As an **Incident Lead**, I want to update status and severity, so that everyone knows where the incident stands.

**Priority:** Must
**Traces to:** FR-04, FR-06, DR-03
**Status:** Built

**Acceptance criteria:**
- Given a valid transition, then status updates and is recorded with actor and time.
- Given an invalid transition, then it is rejected and the incident is unchanged.
- Given I change severity, then a reason is required, and the SLA targets copied at creation stay unchanged (D09/D10).
- Then the board can be sorted by severity and time remaining.

---

## US-11: Maintain incident timeline

**Story:** As a **responder** (an Engineer or Admin on the incident), I want to record actions, decisions, and corrections on a timeline, so that there's an accurate history of the incident.

**Priority:** Must
**Traces to:** FR-08, FR-09
**Status:** Built

**Acceptance criteria:**
- Then system events (alerts, status changes, assignments, notifications) are added automatically.
- Given I add a comment, action, decision, or finding, then it shows my name and time.
- Given I correct an entry, then a new entry with my name, linked to the original, is added and the original text stays unchanged.

---

## US-12: Track SLAs

**Story:** As a **Service Owner**, I want to see response and resolution clocks and breaches, so that I know if targets are being met.

**Priority:** Must
**Traces to:** FR-16, DR-04
**Status:** Built

**Acceptance criteria:**
- Given an incident is created, then both clocks start with deadlines from service targets and severity.
- Then acknowledgement stops only the response clock; resolution stops the resolution clock.
- Then remaining time is shown and breaches are clearly marked.

---

## US-13: Resolve incident

**Story:** As an **On-Call Engineer**, I want to record the cause and resolution steps and resolve the incident, so that recovery is documented even if the root cause is unknown.

**Priority:** Must
**Traces to:** FR-10, DR-11
**Status:** Built. There is no separate cause field: causes are findings on the timeline, and resolving needs only a recovery note

**Acceptance criteria:**
- Given I record suspected or confirmed causes, steps and recovery evidence as findings, comments and evidence links, then they are saved on the timeline.
- Given recovery is verified but the cause is unknown, then I can resolve with only a recovery note; no cause is required, and the postmortem records it later.
- Given one alert recovers while others are still firing, then the incident is not auto-resolved.

---

## US-14: Write postmortem

**Story:** As an **Incident Lead**, I want to prepare a postmortem with action items, so that the team learns and prevents repeats.

**Priority:** Must
**Traces to:** FR-11, DR-06
**Status:** Built

**Acceptance criteria:**
- Given I create a postmortem, then it includes summary, impact, findings, timeline, resolution, and follow-ups, with the timeline visible while writing.
- Then each action item has an owner, due date, and status.
- Then action items can stay open after the incident is CLOSED.
- Given an incident reached SEV1 or SEV2 at any point, when someone tries to close it without a postmortem reviewed by someone other than its author, then closing is refused and the incident stays RESOLVED. Editing a reviewed postmortem needs a new review.
- *Could:* a draft is generated from the timeline.

---

## US-15: Search past incidents

**Story:** As an **On-Call Engineer**, I want to search previous incidents, so that I can reuse past findings and fixes.

**Priority:** Must
**Traces to:** FR-17
**Status:** Built. The test from a search result through to its postmortem is designed but not yet run (traceability)

**Acceptance criteria:**
- Given I search by keyword and filter by service, severity or status, then matching incidents are listed, and each opens its incident with its findings, fixes and postmortem.
- Then only incidents I'm allowed to view appear.

---

## US-16: View dashboard

**Story:** As an **Engineering Manager**, I want a dashboard with filters and trends, so that I can spot problem areas.

**Priority:** Must (live updates: Should)
**Traces to:** FR-12, DR-07.2
**Status:** Built in part. Insights has counts, severity and service breakdowns, response and resolution times over 7, 30 or 90 days; the incident list filters by service, severity and status. No date-range or team filter (FR-12.2)

**Acceptance criteria:**
- Then Insights shows total, open, and resolved counts, counts by severity and service, and response and resolution times, over 7, 30 or 90 days.
- Given I filter the incident list by severity, status or service, then results update. *Not built:* a date-range or team filter (FR-12.2).
- Then metrics are team- or service-level, not individual rankings.
- *Should:* changes appear without refresh; a dropped connection is shown.

---

## US-17: View audit log

**Story:** As a **Compliance / Audit** reviewer, I want an audit log no one can change through the application, so that I can verify what happened and who changed what.

**Priority:** Must
**Traces to:** FR-13
**Status:** Built

**Acceptance criteria:**
- Then incident, permission, service, and escalation changes are recorded with actor, action, time, and item.
- Then no one, including admins, can edit or delete entries through the app.

---

## US-18: AI investigation help

**Story:** As an **On-Call Engineer**, I want AI suggestions I review before acting, so that I can investigate faster without losing control.

**Priority:** Should
**Traces to:** FR-18, FR-19, DR-10.2
**Status:** Built. The AI service runs locally, not on the deployed app (D37)

**Acceptance criteria:**
- Then suggestions are labelled AI-generated and list the records used.
- Then I must accept or reject each suggestion, and the decision is recorded.
- Then AI never changes status, calculates SLAs, or runs fixes.
- Given AI is down or times out, then all core functions still work.

---

## US-19: Deployment tracking and DORA

**Story:** As an **Engineering Manager**, I want to link incidents to deployments and see DORA metrics, so that I can see how releases affect stability.

**Priority:** Should
**Traces to:** FR-20
**Status:** Built in part. Deploys are recorded and linked to incidents; the DORA reports are not built (FR-20.2)

**Acceptance criteria:**
- Given deployments are recorded, then incidents can be linked to them.
- Given data is missing, then the metric shows "unavailable," not zero.
- *Not built:* the four DORA reports (FR-20.2); missing values on Insights already show "No data yet".

---

## US-20: Publish customer updates

**Story:** As a **Communications Lead**, I want to publish approved updates separate from internal notes, so that customers are informed without leaking internal details.

**Priority:** Could
**Traces to:** FR-21
**Status:** Built. Publishing by the incident's Lead, its Comms or an Admin is the approval (D45)

**Acceptance criteria:**
- Then public updates are stored separately from internal notes.
- Then only the incident's Lead, its Comms or an Admin can publish, and publishing is the approval; there is no second approver (D45).

---

## US-25: Personal access tokens for AI tools

**Story:** As an **On-Call Engineer**, I want a personal access token for my AI assistant, so that it can read incidents as me without my password.

**Priority:** Should
**Traces to:** FR-23, NFR-04
**Status:** Built

**Acceptance criteria:**
- Given I create a token with a name, then it is shown once, and only its hash is stored.
- Then the token acts as me, with my current role: a Viewer's token cannot do what an Engineer does.
- Given I revoke a token, or an Admin disables my account, then it stops working at once.
- Given a token is 90 days old, then it stops working (D38).
- Then a token cannot create or list tokens; that needs a normal login.
- Then creating and revoking are audited, and a token never appears in a log.

---

## US-26: Service map and blast radius

**Story:** As an **On-Call Engineer**, I want to see which services depend on the one that is failing, so that I know what else may break.

**Priority:** Should
**Traces to:** FR-14.2, FR-24
**Status:** Built

**Acceptance criteria:**
- Given an Admin records that service A depends on service B, then the map shows the link from A to B.
- Then each service on the map shows its health: Operational, Degraded, Down, or Unknown.
- Given B fails, then its blast radius lists every service that depends on it, directly or through others, each once, even when the links form a cycle.
- Then a link is shown as a possible relationship, never as proof of a shared cause.
- Then every change to the links is audited.

---

## US-27: Runbooks on the incident

**Story:** As an **On-Call Engineer**, I want the service's runbook on the incident page, so that I can follow known steps instead of starting from scratch.

**Priority:** Should
**Traces to:** FR-25
**Status:** Built

**Acceptance criteria:**
- Given a service has runbooks, then its incidents' pages offer them.
- Then the steps keep the order they were written in.
- Then Engineers and Admins write runbooks, everyone can read them, and every change is audited.

---

## US-28: Search a service's logs

**Story:** As an **On-Call Engineer**, I want to search a service's logs from inside Settle, so that I can find errors without opening another tool.

**Priority:** Should
**Traces to:** FR-26, D34
**Status:** Built

**Acceptance criteria:**
- Given a service, a level, some text, and a time range, then the matching log lines are shown, newest first.
- Then clicking a field in a JSON log line filters by it, and live tail shows new lines while it is on.
- Given Grafana is slow or down, then the page says so, and the rest of Settle keeps working.
- Then the read token stays on the server; the browser never sees it.

---

## US-29: Metrics dashboards

**Story:** As a **Service Owner**, I want request rate, error rate, and latency for my service, so that I can see when it is unhealthy and whether a fix worked.

**Priority:** Should
**Traces to:** FR-27, FR-09.3
**Status:** Built

**Acceptance criteria:**
- Given a service and a time range, then charts show request rate, error rate, and latency (p50 and p95).
- Then an incident's page shows the same charts for its service and time window.
- Given Grafana is down, then the charts say so, and nothing else breaks.

---

## US-30: Ask an AI assistant through MCP

**Story:** As an **On-Call Engineer**, I want to ask my AI assistant (Claude or Cursor) about incidents, so that I can investigate from the tool I already use.

**Priority:** Should
**Traces to:** FR-28, FR-18, DR-10.2
**Status:** Built

**Acceptance criteria:**
- Given I connect with my personal access token, then the assistant sees only what I may see.
- Then the read tools cover incidents and their timelines, history search, services, on-call, alerts, the service map, and runbooks.
- Then the comment and acknowledgement tools act as me and are audited as via MCP.
- Then acknowledgement follows the usual OPEN to ACKNOWLEDGED rule. There is no tool to set another status, declare, or close an incident (D38).
- Given the API refuses a call, then the assistant gets a readable error.

---

## US-31: Sign up and create an org

**Story:** As a **new user**, I want to sign up and create an org for my team, so that we can use Settle without anyone setting it up for us.

**Priority:** Must
**Traces to:** FR-01.4 to FR-01.6, D48
**Status:** Built

**Acceptance criteria:**
- Given I sign up with an email, password, my name, and an org name, then the org exists, I am its Admin, and I am signed in.
- Given the email is already used, then sign-up is refused and nothing is created.
- Then I see only my org's services, incidents, and alerts, and other orgs never see mine.
- Then I add people to my org with a role, and the org always keeps at least one Admin.
