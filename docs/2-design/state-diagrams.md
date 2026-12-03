# State Diagrams

Four things in Settle change state over time in ways that matter to the rules: an incident, its escalation,
an uptime monitor, and a heartbeat. This document draws each one, explains every arrow, and names the code
and tests behind it. Nine smaller lifecycles are described at the end in a sentence or two each.

Checked against PR #317 at `ddbe45a`. Based on Utsav Bechara's state diagrams, whose editable draw.io version is
[diagrams/state/state-diagrams.drawio](diagrams/state/state-diagrams.drawio).

## How to read the diagrams

Each arrow is labelled with what makes the change happen. Where it matters, the table under the diagram adds
the condition that must hold (the guard) and what the system does as a result (the effect), in the usual
form *trigger [guard] / effect*.

Only the incident and the escalation task store their state as a column (`IncidentStatus`,
`EscalationTaskState`). An uptime monitor and a heartbeat have no status field: their state follows from a few
fields (a failure count, an alert id, an `enabled` flag, a few timestamps). Their diagrams name those states so
they can be discussed, and say which fields each one stands for.

---

## 1. Incident

An incident moves forward from OPEN to CLOSED along one path, with a single loop between INVESTIGATING and
MONITORING for when a fix doesn't hold. Nothing moves backwards past that loop, and a closed incident never
reopens.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> OPEN : declared, or opened by an alert
  OPEN --> ACKNOWLEDGED : acknowledged
  ACKNOWLEDGED --> INVESTIGATING
  INVESTIGATING --> IDENTIFIED : cause found
  INVESTIGATING --> MONITORING : fix applied before the cause is clear
  IDENTIFIED --> MONITORING : fix applied
  MONITORING --> INVESTIGATING : problem came back
  MONITORING --> RESOLVED : recovery confirmed
  RESOLVED --> CLOSED
  CLOSED --> [*]
```

| From → to | Trigger | Guard | Effect |
| --- | --- | --- | --- |
| (start) → OPEN | `IncidentService.createIncident`, or `createIncidentFromAlert` when an alert matches no unresolved incident on the same service, source and key | The service has an SLA target for the severity | Response and resolution targets are copied from the service and never change after this. Both clocks start at the creation time. An on-call person or fallback contact becomes the assignee if available. A task starts only if the service has a policy with steps |
| OPEN → ACKNOWLEDGED | `POST /api/incidents/{id}/acknowledge` | Admin or Engineer; the version the caller saw is still current | The person who acknowledged becomes the assignee (Lead). The response clock stops; the resolution clock keeps running. Escalation is cancelled |
| ACKNOWLEDGED → INVESTIGATING, INVESTIGATING → IDENTIFIED, IDENTIFIED → MONITORING, INVESTIGATING → MONITORING, MONITORING → INVESTIGATING | `POST /api/incidents/{id}/transitions` | Admin or Engineer; version current; `TransitionPolicy.isLegal(from, to)` | Status changes; a timeline entry records who and when |
| MONITORING → RESOLVED | `POST /transitions` | As above, plus a recovery note that is not blank | The resolution clock stops (`resolvedAt` is set) |
| RESOLVED → CLOSED | `POST /transitions` | As above. If the incident was ever SEV1 or SEV2 (`highestSeverity`), its postmortem must be REVIEWED | The incident is closed. Comments and evidence can still be added; open follow-ups stay open |

**What is refused.**
- **Illegal moves:** only the eight moves above are legal. The other 41 of the 49 status pairs, including staying in the same status, get 409.
- **Acknowledging through `/transitions`:** refused with 409 "Acknowledge the incident instead", even though `isLegal(OPEN, ACKNOWLEDGED)` is true. Acknowledging has its own endpoint because it does more than change the status.
- **Other refusals:** a stale version gets 409, a missing recovery note 400, a Viewer 403.

**What does not change the status.** Changing severity (which raises `highestSeverity` but never lowers it, and
leaves the SLA targets alone), reassigning, giving someone a role, an alert joining the incident, comments,
evidence links and corrections. Comments, evidence and corrections are separate timeline rows; they don't touch
the incident's version, so two people can comment at the same moment.

**Code:** `IncidentStatus`, `Incident`, `TransitionPolicy.isLegal`, `IncidentService.acknowledgeIncident` and
`transitionIncident`, `PostmortemService.requireReviewedForClosure`.
**Tests:** `TransitionPolicyTest` (basis paths TC-WB-01 to 11), `TransitionPolicyPropertyTest` (all 49 pairs),
`AcknowledgeTest`, `AcknowledgeRaceTest`, `IncidentStatusTest`, `PostmortemTest`, `PostmortemConcurrencyTest`.

---

## 2. Escalation task

When an incident opens on a service that has an escalation policy, Settle copies the policy's steps into an
escalation task for that incident. A worker then walks through the steps until someone acknowledges or the steps
run out. Escalation only notifies people. It never changes who the incident is assigned to.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> PENDING : incident opened, service has a policy with steps
  PENDING --> PENDING : step due / notify that step's responder
  PENDING --> EXHAUSTED : no steps left / notify the fallback contact once
  PENDING --> CANCELLED : acknowledged, or no longer OPEN
  EXHAUSTED --> [*]
  CANCELLED --> [*]
```

| From → to | Trigger | Guard | Effect |
| --- | --- | --- | --- |
| (start) → PENDING | `EscalationService.createTaskForIncident` | The service has a policy with at least one step. Otherwise no task is created at all | The steps are copied (`EscalationTaskStep`), so editing the policy later doesn't change an incident already escalating. The first step is due after its wait |
| PENDING → PENDING | `EscalationWorker` finds the task due | Now is at or after `nextDueAt`, the incident is still OPEN, and a next step exists | The step's responder is notified (`PAGE`) and a timeline entry is written. The incident's version is bumped, so the losing edit in a race rolls back. `advanceToStep` sets the next deadline |
| PENDING → EXHAUSTED | Worker, last step passed | The fallback contact hasn't been notified yet | If the service has a fallback contact, they are notified once; if not, the timeline says no fallback is configured. Either way `markFallbackNotified` ends the task. The incident stays OPEN until someone acknowledges |
| PENDING → CANCELLED | `acknowledgeIncident` calls `cancelTaskForIncident`; or the worker finds the incident no longer OPEN | The task is PENDING | Nothing more is sent |

**Restarts.** Deadlines live in the database (`escalation_task.next_due_at`), not in memory. After the backend
has been down, an overdue step runs once, and the next responder gets their full wait counted from that moment.

**Code:** `EscalationTask` (`advanceToStep`, `markFallbackNotified`, `markExhausted`, `cancel`),
`EscalationTaskState`, `EscalationService`, `EscalationWorker`.
**Tests:** `EscalationServiceTest`, `EscalationWorkerTest`, `EscalationWorkerOrgTest`,
`EscalationIntegrationTest` (TC-FR-07.3a to TC-FR-07.7a), `AcknowledgeRaceTest`.

---

## 3. Uptime monitor

Settle's own uptime monitor checks a URL on a schedule. The monitor counts consecutive failures. A threshold of one raises an alert on the first failure. Then exactly one alert is raised, however long the
outage lasts.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> NotChecked : created enabled
  [*] --> Paused : created disabled
  NotChecked --> Up : check passes
  NotChecked --> Failing : check fails below the threshold
  NotChecked --> Alerting : first failure meets the threshold
  Up --> Failing : check fails below the threshold
  Up --> Alerting : first failure meets the threshold
  Failing --> Failing : fails again, still under the threshold
  Failing --> Alerting : reaches the threshold / raise one alert
  Alerting --> Alerting : fails again / no new alert
  Failing --> Up : check passes
  Alerting --> Up : check passes / alert marked recovered
  NotChecked --> Paused : disabled
  Up --> Paused : disabled
  Failing --> Paused : disabled
  Alerting --> Paused : disabled
  state resume <<choice>>
  Paused --> resume : enabled again
  resume --> NotChecked : no check saved
  resume --> Up : no failures saved
  resume --> Failing : failures saved, no alert
  resume --> Alerting : alert still active
```

| State | Fields that define it |
| --- | --- |
| NotChecked | `enabled`, no `lastCheckedAt` yet |
| Up | `enabled`, `consecutiveFailures = 0`, no active alert |
| Failing | `enabled`, `consecutiveFailures > 0`, no active alert |
| Alerting | `enabled`, `activeAlertId` set |
| Paused | `enabled = false`; the worker skips it, and the saved counts stay as they were |

| Trigger | Guard | Effect |
| --- | --- | --- |
| A check fails (`recordFailure`) | The result is for the monitor's current version and it is still enabled | The failure count goes up; the first failure records when the outage started. When the count reaches `failureThreshold` and there is no alert yet, `AlertService.raiseMonitorAlert` raises one SEV2 alert, which opens or joins an incident, and `alertRaised` remembers it. With a threshold of 1 the first failure alerts straight away |
| A check passes (`recordSuccess`) | Same | The count and outage start are cleared. If an alert was active it is marked recovered and the timeline says MONITOR_RECOVERED. The recovery leaves the incident status unchanged |
| The URL or service is changed (`change`) | — | The count, outage, alert link and last check are reset. A passing check on the new target leaves the previous alert unchanged |

**Screen labels.** These are worker states. The monitor screen shows Down when `outageStartedAt` is set, which can precede an active alert.

**Stale results.** The HTTP check runs outside any database transaction. When its result comes back,
`MonitorCheckRecorder` throws it away if the monitor was deleted, disabled or edited meanwhile.

**Code:** `UptimeMonitor` (`recordFailure`, `recordSuccess`, `alertRaised`, `change`), `MonitorWorker`,
`MonitorCheckRecorder`, `HttpProbe`, `AlertService.raiseMonitorAlert`.
**Tests:** `MonitorCheckTest` (TC-FR-22.1a to TC-FR-22.3a), `MonitorWorkerTest`, `MonitorControllerTest`,
`HttpProbeTest`, `MonitorTargetGuardTest`.

---

## 4. Heartbeat

A heartbeat is the opposite of an uptime check: instead of Settle calling a service, a scheduled job calls
Settle's ping URL. If the ping doesn't arrive within the interval plus a grace period, the job is assumed dead
and one alert is raised.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> Waiting : created enabled
  [*] --> Paused : created disabled
  Waiting --> OnTime : ping
  OnTime --> OnTime : ping / new deadline
  Waiting --> Late : deadline passes
  OnTime --> Late : deadline passes
  Late --> OnTime : ping before an alert is stored
  Late --> Alerting : worker finds grace elapsed / raise one alert
  Alerting --> OnTime : ping / alert marked recovered
  Waiting --> Paused : disabled
  OnTime --> Paused : disabled
  Late --> Paused : disabled
  Alerting --> Paused : disabled
  Paused --> Paused : ping / deadlines updated, alert recovered
  state resume <<choice>>
  Paused --> resume : enabled again
  resume --> Waiting : no ping and deadline still ahead
  resume --> OnTime : last ping exists and deadline still ahead
  resume --> Late : deadline passed and no active alert
  resume --> Alerting : active alert retained
```

| State | Fields that define it |
| --- | --- |
| Waiting | `enabled`, no `lastPingAt` yet, now is at or before `nextDueAt`. At creation the first deadline is now plus the interval |
| OnTime | `enabled`, pinged, now is at or before `nextDueAt` |
| Late | `enabled`, past `nextDueAt`, no alert yet. The worker can raise one at or after `lateAfter` |
| Alerting | `enabled`, `activeAlertId` set |
| Paused | `enabled = false`; the worker skips it |

| Trigger | Guard | Effect |
| --- | --- | --- |
| A ping (`HeartbeatService.ping` → `recordPing`) | A valid token. **Not** checked: whether the heartbeat is enabled | `lastPingAt` is set and the next deadline becomes the ping time plus the interval (`lateAfter` adds the grace). An active alert is marked recovered. Its incident status is unchanged |
| The grace period passes (`HeartbeatWorker` → `recordOverdue` → `recordMissed`) | Enabled, no active alert, now is at or after `lateAfter`, and the heartbeat wasn't edited meanwhile | One SEV2 alert is raised and remembered |
| Edited (`change`) | — | A new service resets the ping and alert fields. A new interval or grace recomputes the deadlines from the last ping, or from now if there was none |

**Screen labels.** The heartbeat screen shows Missed once grace has elapsed, even before the worker commits an alert. The screen waits for the first ping until that grace cutoff.

**A ping to a paused heartbeat still counts.** The ping endpoint finds the heartbeat by its token and records the
ping without checking `enabled`, so the deadlines move and an active alert is recovered while the heartbeat
stays paused. "Late" isn't stored either: the worker finds overdue heartbeats with a query
(`HeartbeatRepository.findOverdue`: enabled, no active alert, `lateAfter` passed).

**Code:** `Heartbeat` (`recordPing`, `recordMissed`, `alertRaised`, `change`), `HeartbeatService`,
`HeartbeatWorker`, `HeartbeatRecorder`, `HeartbeatRepository.findOverdue`.
**Tests:** `HeartbeatTest` (including a valid ping and recovery while paused, TC-HBd), `HeartbeatScheduleTest`, `HeartbeatRecorderTest`, `HeartbeatWorkerTest`,
`HeartbeatControllerTest`.

---

## 5. Smaller lifecycles

**Alert** (`AlertStatus`: NEW, ATTACHED). Set once, when the alert arrives, and never changed: NEW means it
opened a new incident, ATTACHED means it joined an incident, not yet resolved or closed, with the same service,
source and correlation key. A monitor or heartbeat recovery is recorded separately, in `recoveredAt`.

**Postmortem** (`PostmortemStatus`: DRAFT, REVIEWED). Saved as DRAFT. An Engineer or Admin other than the author
can mark it REVIEWED; the author can't review their own. Editing a reviewed postmortem puts it back to DRAFT,
so it has to be reviewed again.

**Follow-up** (`FollowUpStatus`: OPEN, IN_PROGRESS, DONE). Any status can move to any other. Moving to DONE
records when it was completed and adds a timeline entry; moving out of DONE clears that date. Follow-ups can stay
open after the incident is closed.

**Suggested AI action** (`ActionDecision`: none yet, ACCEPTED, REJECTED). Starts undecided. The first person to
accept or reject it wins: the update only applies while the decision is still empty, so a second decision gets
409. Accepting records a decision; it doesn't run anything or change the incident.

**Outbox event** (`OutboxStatus`: PENDING, SENT, FAILED). Written as PENDING in the same transaction as the
change it describes; today every new event is a NOTIFICATION_CREATED. The relay marks it SENT only after RabbitMQ
confirms it and the `settle.email` queue has taken it; anything else leaves it PENDING for the next pass.
Escalation events written before the email worker existed stay PENDING, since the relay no longer picks them up.
FAILED exists in the enum but nothing sets it.

**Email delivery** (`EmailDelivery.Status`: SENT, SKIPPED, FAILED). Written once per RabbitMQ message, straight
into its final state; a message that already has a row is not sent again. SKIPPED when the Resend key is blank, the org is outside `MAIL_ALLOWED_ORGS`, or the recipient is disabled. SENT, with the time, once Resend accepts it. FAILED after the third refusal,
when the message moves to `settle.email.failed`; a FAILED message that comes back is rejected again, never
resent.

**Public update** (`PublicUpdateStatus`: INVESTIGATING, IDENTIFIED, MONITORING, RESOLVED). Each update is a new
row; none is edited. For a published service, the page shows an incident with a public update as active until the latest public update is RESOLVED or the internal incident is RESOLVED or CLOSED.

**Personal access token** (no status column). Active until it is revoked or its 90 days are up. It also stops
working while its owner's membership is disabled, and it always carries the owner's current role.

**Membership** (`enabled`, plus a role). Enabled when created. An Admin can disable and enable members, but can't
disable themselves, and the org can never be left without an enabled Admin. Disabling someone ends their sessions and blocks their access tokens. An open live-update stream closes at its next heartbeat check, scheduled every 25 seconds.
