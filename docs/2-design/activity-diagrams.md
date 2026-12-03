# Activity diagrams

Three UML activity diagrams of the flows where most of Settle's rules meet: an alert arriving from a monitoring
tool, the escalation of an unacknowledged incident, and a responder taking an incident from OPEN to CLOSED.
Each is drawn from the code named in its title and was checked against it on 3 December 2026 (PR #317 at
`886d706`). Swimlanes show who acts. The same flows appear as sequence diagrams in the sprint records
([Sprint 2](../3-project-management/sprints/sprint-2.md#sequence-diagram) for alerts,
[Sprint 3](../3-project-management/sprints/sprint-3.md#sequence-diagram) for acknowledgement) and as state
machines in [state-diagrams.md](state-diagrams.md).

Source: [diagrams/activity/activity-diagrams.puml](diagrams/activity/activity-diagrams.puml) (PlantUML). After changing it, run
`java -jar plantuml.jar -tsvg docs/2-design/diagrams/activity/activity-diagrams.puml` and then repeat with `-tpng`.

## 1. Alert intake

![Activity diagram: alert intake](diagrams/activity/activity-alert-intake.svg)

The checks run in this order: the tool's token (`ToolTokenInterceptor`), its rate limit, the request's fields,
then `AlertService`. The service's row lock makes alerts for one service wait for each other, so two alerts
with one correlation key can't both open an incident. The unique key on (`org_id`, `source`, `event_id`) is the last
guard against a duplicate arriving at the same moment for another service. Uptime monitors and heartbeats
raise their alerts through the same path from the service lookup on (`raiseMonitorAlert`); they run inside
the backend, so they skip the token and rate-limit checks.

Tests: `AlertWebhookTest`, `AlertIntakeServiceTest`, `AlertGroupingTest`, `AlertWebhookOrgTest`.

## 2. Escalation

![Activity diagram: one pass of the escalation worker](diagrams/activity/activity-escalation.svg)

`EscalationWorker` runs every 5 seconds (`app.escalation.worker-delay-ms`). Each task gets its own transaction,
so one lost race or failure rolls back only that task. Forcing the incident's version up means that whichever
of an escalation step and an acknowledgement commits second fails and changes nothing. A restart loses no
step, because the deadlines are stored, and repeats none, because a step that committed has moved the
deadline.

Tests: `EscalationIntegrationTest` (rules E1 to E5, restart, and the race with acknowledgement in both orders),
`EscalationServiceTest`, `EscalationWorkerTest`, `EscalationWorkerOrgTest`.

## 3. Responding to an incident

![Activity diagram: from OPEN to CLOSED](diagrams/activity/activity-incident-lifecycle.svg)

OPEN changes only through acknowledgement. Every other change goes through `TransitionPolicy.isLegal`, with
the version the responder saw. The closing gate looks at the highest severity the incident ever had, so
lowering a SEV1 to SEV3 doesn't skip the postmortem. The postmortem must be reviewed by someone other than
its author.

Tests: `AcknowledgeTest`, `AcknowledgeRaceTest`, `TransitionPolicyTest`, `IncidentStatusTest`,
`IncidentControllerTransitionTest`, `PostmortemTest`.

## The Lab 6 activity diagram

[final-activity-diagram.png](diagrams/activity/final-activity-diagram.png) and its hand-drawn draft
[Activity_Diagram.jpeg](diagrams/activity/Activity_Diagram.jpeg) were drawn for Lab 6, before the code. They are kept as the design-time record. The
code differs from them in three places, and the diagrams above follow the code:

- **No automatic resolution.** Lab 6 resolves an incident once all its alerts recover. Settle never does:
  a monitor's recovery marks its alert recovered and adds a timeline entry, and a person resolves the
  incident (FR-22.3).
- **Attaching an alert changes nothing else.** Lab 6 reassesses severity and SLA urgency when an alert joins
  an incident. Settle only links the alert; the SLA targets stay as they were copied at creation.
- **No teams.** Lab 6 sets a team on a new incident. Settle assigns the on-call person or the fallback contact.
