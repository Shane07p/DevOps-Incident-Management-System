# Object design

The backend's classes by module, the patterns they follow, their key operations, and the rules they enforce.
The class diagrams are in the [sprint records](../3-project-management/sprints/README.md) and
[diagrams/class/](diagrams/class/). The full version, with each module's rules and tests, is
[object-design-detail.md](object-design-detail.md).

## 1. Layers

Every module has the same layers: a **controller** takes the HTTP request, a **service** applies the rules, a
**repository** reads and writes the database, and **entities** are the stored records. Controllers return DTOs
(records), never entities. `ArchitectureTest` checks these rules on every build.

## 2. Modules

| Module | Entities | Services and other classes |
| --- | --- | --- |
| Accounts and organizations | `AppUser`, `Organization`, `Membership`, `PersonalAccessToken`, `UserIdentity` | `AuthService`, `SignupService`, `OAuthSignInService`, `UserAdminService`, `ProfileService`, `PersonalAccessTokenService`, `OrgContext` |
| Service catalog | `ServiceEntity`, `SlaTarget`, `OnCallShift`, `ServiceDependency`, `Runbook` | `ServiceCatalogService`, `OnCallService`, `ServiceMapService`, `RunbookService` |
| Alert intake | `MonitoringTool`, `Alert` | `ToolService`, `AlertService`, `AlertDeduplicationService`, `AlertCorrelationService`, `GrafanaAlertService` |
| Incidents and timeline | `Incident`, `TimelineEntry` | `IncidentService`, `TransitionPolicy`, `SlaCalculator` |
| Escalation and notifications | `EscalationPolicy`, `EscalationStep`, `EscalationTask`, `Notification`, `Outbox`, `EmailDelivery` | `EscalationService`, `EscalationWorker`, `NotificationService`, `OutboxRelay`, `EmailWorker` |
| Postmortems and follow-ups | `Postmortem`, `FollowUp` | `PostmortemService`, `FollowUpService` |
| AI features | `Investigation`, `InvestigationHypothesis`, `InvestigationAction` | `InvestigationService`, `DraftService`, `IncidentSimilarityService`, `TriageHintService` |
| Public status page | `PublicUpdate` | `PublicUpdateService`, `PublicStatusService` |
| Monitors and heartbeats | `UptimeMonitor`, `MonitorCheckResult`, `Heartbeat` | `MonitorWorker`, `MonitorCheckRecorder`, `HeartbeatService`, `HeartbeatWorker` |
| Deployments | `Deployment`, `IncidentDeployment` | `DeploymentService` |
| Live updates | — | `EventStreamService`, `IncidentChangeEventListener` |
| Audit log | `AuditEntry` | `AuditService`, `AuditQueryService` |
| Telemetry | `TelemetryConnection` | `TelemetryConnectionService`, `TelemetryService`, `TokenCipher` |
| Insights | — | `InsightsService` |

## 3. Patterns

| Pattern | Where |
| --- | --- |
| Layered controller → service → repository, DTO records | Every module |
| Optimistic locking (`@Version`, `expectedVersion`) | `Incident`, `ServiceEntity`, `Postmortem`, `FollowUp`, `TelemetryConnection` and others |
| Row locks where requests must queue | Incident numbers per org, alert grouping per service |
| Transactional outbox | `Outbox` with `OutboxRelay` to RabbitMQ |
| Observer after commit | `IncidentChangeEventListener` sends live updates only for committed changes |
| Multi-tenancy | `@TenantId` and `OrgContext` keep each org's data its own |
| Strategy | AI providers in the AI service (`OllamaProvider`, `MockProvider`) |

## 4. Key operations

`+` is a public operation.

| Module and class | Operations |
| --- | --- |
| Auth and org · `AuthService`, `SignupService` | `+ login(request: LoginRequest): LoginResponse`, `+ signup(request: SignupRequest): LoginResponse` |
| Profile · `ProfileService` | `+ rename(userId: long, orgId: long, displayName: String): ProfileResponse` |
| Catalog · `ServiceCatalogService`, `RunbookService` | `+ updateStatusPage(id: Long, request: UpdateServiceStatusPageRequest, actorId: Long): ServiceResponse`, `+ list(serviceId: Long): List<RunbookResponse>` |
| On-call · `OnCallService` | `+ resolveAssignee(service: ServiceEntity, at: Instant): AppUser` |
| Alert · `AlertService`, `AlertCorrelationService` | `+ processAlert(tool: MonitoringTool, request: AlertRequest): AlertAcceptedResponse`, `+ findMatchingIncident(serviceId: Long, source: String, correlationKey: String): Optional<Incident>` |
| Incident · `Incident`, `IncidentService` | `+ acknowledge(acknowledger: AppUser, now: Instant): void`, `+ transitionIncident(incidentId: Long, request: TransitionRequest, actorId: Long): IncidentResponse` |
| Escalation · `EscalationService` | `+ createTaskForIncident(incident: Incident, now: Instant): void`, `+ executeEscalationStep(taskId: Long, now: Instant): boolean` |
| Notification · `EmailWorker` | `+ deliver(message: Message): void` |
| Postmortem · `PostmortemService` | `+ review(incidentId: Long, expectedVersion: long, actorId: Long): PostmortemResponse`, `+ requireReviewedForClosure(incident: Incident): void` |
| Follow-up · `FollowUpService` | `+ update(followUpId: Long, request: UpdateFollowUpRequest, actorId: Long): FollowUpResponse` |
| AI · `InvestigationService`, `DraftService` | `+ investigate(incidentId: Long, actorId: Long): InvestigationResponse`, `+ generateDraft(incidentId: Long, kind: DraftKind): DraftResponse` |
| Public status · `PublicUpdateService`, `PublicStatusService` | `+ publish(incidentId: Long, request: PublicUpdateRequest, actorId: Long): PublicUpdateResponse`, `+ statusPage(slug: String): PublicStatusResponse` |
| Uptime · `MonitorCheckRecorder` | `+ record(due: DueMonitor, outcome: ProbeOutcome, checkedAt: Instant): boolean` |
| Heartbeat · `HeartbeatService`, `HeartbeatRecorder` | `+ ping(token: String): HeartbeatPingResponse`, `+ recordPing(heartbeatId: Long, pingedAt: Instant): HeartbeatPingResponse` |
| Deploy · `DeploymentService` | `+ processDeploy(tool: MonitoringTool, request: DeployWebhookRequest): DeployWebhookResponse` |
| Events · `TimelineEntryListener`, `EventStreamService` | `+ persisted(entry: TimelineEntry): void`, `+ broadcastIncidentChanged(orgId: Long, incidentId: Long): void` |
| Audit · `AuditService` | `+ record(actor: AppUser, action: AuditAction, itemType: AuditItemType, itemId: long, details: String): AuditEntry` |
| Telemetry · `TelemetryConnectionService` | `+ save(request: TelemetryConnectionRequest, actorId: long): TelemetryConnectionResponse`, `- requireVersion(connection: TelemetryConnection, expectedVersion: Long): void` |
| Insights · `InsightsService` | `+ getInsights(days: int): InsightsResponse` |

## 5. Contracts

The domain rules, where each is enforced and how it is tested.

| Rule | What always holds | Enforced in | Tested by |
| --- | --- | --- | --- |
| SLA targets are fixed | The incident holds its own copy; later edits to the service, severity changes, alerts and reassignment don't change it | `IncidentService.createIncident`, `Incident` | `IncidentTest`, TC-FR-16.3a |
| Both clocks start at creation | Response stops at the first accepted acknowledgement; resolution stops at RESOLVED. Acknowledging doesn't stop the resolution clock | `Incident.acknowledge`, `transitionIncident` | `AcknowledgeTest`, `SlaTest` |
| A breach means going over | Elapsed equal to the target is met; any greater duration is a breach | `SlaCalculator.isBreached` | `SlaTest`, `SlaPropertyTest` |
| First acknowledger leads | Caller is the assignee; any second acknowledgement gets 409 | `IncidentService.acknowledgeIncident` | `AcknowledgeRaceTest`, TC-ACK-OWNER |
| Escalation notifies only | Responder notified; assignee unchanged; incident version bumped | `EscalationService.executeEscalationStep` | `EscalationIntegrationTest` |
| Only legal transitions | Status changes only along the eight allowed moves | `TransitionPolicy.isLegal`, `transitionIncident` | `TransitionPolicyTest`, `TransitionPolicyPropertyTest` |
| Closing a major incident needs a review | Closes only if the postmortem is REVIEWED | `PostmortemService.requireReviewedForClosure` | `PostmortemTest` |
| Comments don't contend | A comment is its own timeline row; it neither needs nor bumps the incident's version, and is allowed after CLOSED | `IncidentService.addComment` | `CommentConcurrencyTest`, `IncidentControllerTest.commentsAreAllowedOnClosedIncidents` |
| Timeline and audit are append-only | Nothing is edited or deleted; a correction is a new linked entry | `correctTimelineEntry`; database triggers | `DatabaseSchemaTest` |
| Alerts group by correlation key | Repeats return the saved alert; changed content is 409; only the same service, source and key join an incident | `AlertService.receive` | `AlertGroupingTest`, `AlertWebhookTest` |
| AI never changes incident state | Investigation results and decisions record advice. The incident lifecycle, SLA and escalation rules remain deterministic | `InvestigationService.decideAction`, `DraftService.generateDraft` | `InvestigationIntegrationTest.acceptAndRejectActionsAreAttributedOnTimelineAndExecuteNothing`, `DraftIntegrationTest.eachDraftKindReturnsItsExpectedShapeWithoutSavingAnything` |
| The backend decides | Every request is checked on the server, including its role and its org | `SecurityConfig`, `OrgContext` | `SecurityMatrixTest`, `OrgIsolationTest` |
| UTC timestamps and comparisons | The JVM zone and injected clock are UTC; day-based rules use the UTC date and the frontend formats times in IST | `IncidentManagementApplication`, `FollowUpService.create` | `IncidentManagementApplicationTests` checks the clock zone; `ArchitectureTest` checks clock usage; `FollowUpControllerTest` checks a UTC day boundary |
| AI is optional and called by the backend | Investigation and drafting return 503 and the incident and postmortem remain usable. The backend sends a snapshot; persistence stays in the backend | `InvestigationService.investigate`, `DraftService.generateDraft`, `AiServiceHttp` | `InvestigationIntegrationTest`, `DraftIntegrationTest`, `IncidentAIPanel.test.tsx`, `PostmortemPage.test.tsx` |
| Evidence provenance | The recording includes scenario metadata. Scripted evaluation fixtures are identified as synthetic in the evaluation report | `ai-service/record_scenario.py`, `ai-service/ai_evaluation.py` | `test_recordings.py::test_metadata_matches_scenario_definition`, `test_ai_evaluation.py` checks provenance fields in the report |
