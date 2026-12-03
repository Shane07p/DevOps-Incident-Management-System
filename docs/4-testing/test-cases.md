# Test Cases

Designed test cases for every sprint. The [test plan](test-plan.md) explains the levels and
techniques; results go in [test-report.md](test-report.md).

**IDs** extend the planned checks in [traceability.csv](traceability.csv): `TC-FR-16.3b` is the
second designed case for check `TC-FR-16.3`. Features with no FR yet use their decision ID
(`TC-D36a`).

**Status** is one of:
- **Automated:** a named test implements the case. See the report for the run that exercised it.
- **In review:** the test is in an open PR.
- **Manual:** requires a manual run. The report records its outcome and evidence where available.
- **Planned:** not written yet; the owner and issue are given.
- **Passed (YYYY-MM-DD, commit)** or **Failed (YYYY-MM-DD, commit):** a recorded result for the named
  case. Use a green CI run for an automated pass and cite the dated evidence for a manual result.

[Test report](test-report.md) summarizes runs and links their evidence. [test-cases.csv](test-cases.csv)
copies the case statuses from this file.

**How to use this file:** your issue lists the case IDs you must automate. Name the test so it is
easy to find, put its name in the Test column, and change the status in the same PR.

---

## Sprint 1

### Login and sessions (FR-01.1)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-01.1a | Equivalence (valid) | Correct username and password | 200 with a token, its expiry, and the user | `AuthControllerTest.loginReturnsTokenAndUser` | Automated |
| TC-FR-01.1b | Equivalence (invalid) | Correct username, wrong password | 401 "Invalid username or password" | `AuthControllerTest.wrongPasswordReturns401` | Automated |
| TC-FR-01.1c | Equivalence (invalid) | Unknown username | The same 401 as a wrong password, so usernames can't be guessed | `AuthControllerTest.unknownUserGetsTheSame401AsAWrongPassword` | Automated |
| TC-FR-01.1d | Equivalence (invalid) | Blank username and password | 400 naming each field | `AuthControllerTest.blankFieldsReturn400NamingEachField` | Automated |
| TC-FR-01.1e | Equivalence | Username in different letter case | Logs in; usernames ignore case | `AuthControllerTest.emailIsCaseInsensitive` | Automated |
| TC-FR-01.1f | Equivalence (invalid) | A disabled user logs in | 401 | `AuthControllerTest.aDisabledMembershipGetsTheSame401AsAWrongPassword` | Automated |
| TC-FR-01.1g | State transition | Log out, then reuse the old token | 401 | `AuthControllerTest.logoutMakesTheTokenStopWorking` | Automated |
| TC-FR-01.1h | State transition | Disable a user who holds a valid token | Their next request gets 401 | `AuthControllerTest.tokenStopsWorkingWhenTheUserIsDisabled` | Automated |
| TC-FR-01.1i | Boundary value | Token used after its one-hour expiry | 401 | `AuthControllerTest.tokenExpiresAfterOneHour`, `expiredTokenReturns401` | Automated |
| TC-FR-01.1j | Negative | `GET /api/auth/me` with no token | 401 | `AuthControllerTest.meWithoutTokenReturns401` | Automated |
| TC-FR-01.1k | Equivalence | The login form submitted empty | Field errors shown; no request sent | `LoginPage.test.tsx` (shows a message under each empty field and sends nothing) | Automated |
| TC-FR-01.1l | Equivalence | The server answers 401 to the login form | "Invalid username or password" shown | `LoginPage.test.tsx` (says the username or password is wrong without saying which) | Automated |
| TC-FR-01.1m | Concurrency | Log out while an Admin's role change for the same user commits | The role change stays; the token version counts both | `AuthServiceLogoutTest.logoutKeepsARoleChangedMeanwhile` | Automated |
| TC-FR-01.1n | Concurrency | A role change that read the user before two logouts commits after them | The token version counts all three; the token the second logout revoked gets 401 | `RoleChangeRevocationRaceTest` (Testcontainers) | Automated |
| TC-FR-01.5i | Negative | A signs out and B signs in while B's incidents, notifications, or a request of A's are still loading | B never sees A's data; B's own request is made | `AuthProvider.test.tsx` | Automated |
| TC-FR-01.1o | Negative | A request made with A's token answers 401, or the start-up check of A's saved token answers, after B has signed in | B stays signed in as B | `AuthProvider.test.tsx` | Automated |

### Permissions (FR-01.2): decision table

One row per endpoint; each cell is the expected status. `SecurityMatrixTest` runs every cell.

| Endpoint | Admin | Engineer | Viewer | No token |
| --- | --- | --- | --- | --- |
| `POST /api/auth/login` | 200 | 200 | 200 | 200 |
| `GET /api/auth/me`, `POST /api/auth/logout` | 200 | 200 | 200 | 401 |
| `GET/POST /api/users`, `PUT /api/users/{id}/role` | 2xx | 403 | 403 | 401 |
| `GET /api/members` (enabled members: id and display name) | 200 | 200 | 403 | 401 |
| `GET /api/services`, `GET /api/services/{id}` | 200 | 200 | 200 | 401 |
| `POST /api/services`, `PUT /api/services/{id}` | 2xx | 403 | 403 | 401 |
| `GET /api/incidents`, `GET /api/incidents/{id}` | 200 | 200 | 200 | 401 |
| `POST /api/incidents` | 201 | 201 | 403 | 401 |

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-01.2a | Decision table | Every cell above | The status in the cell | `SecurityMatrixTest.endpointSecurityMatrix` | Automated |
| TC-FR-01.2b | Decision table | Admin-only paths as Engineer and Viewer | 403 | `AuthControllerTest.adminOnlyPathsRefuseOtherRoles` | Automated |
| TC-FR-01.2c | Decision table | Viewer creates an incident | 403 | `AuthControllerTest.viewerCannotCreateIncidents` | Automated |
| TC-FR-01.2d | Equivalence | Health check and API docs with no token | 200 | `AuthControllerTest.healthAndApiDocsNeedNoToken` | Automated |

### User administration (US-01)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-US-01a | Boundary value | Password of 7 characters | 400 naming `password` | `UserAdminControllerTest.passwordBelowEightCharactersReturns400` | Automated |
| TC-US-01b | Boundary value | Password of 8 characters | 201 | `UserAdminControllerTest.passwordAtEightCharactersReturns201` | Automated |
| TC-US-01c | Boundary value | Password of 72 characters | 201 | `UserAdminControllerTest.passwordAtSeventyTwoCharactersReturns201` | Automated |
| TC-US-01d | Boundary value | Password of 73 characters | 400 | `UserAdminControllerTest.passwordAboveSeventyTwoCharactersReturns400` | Automated |
| TC-US-01e | Equivalence (invalid) | Username that differs from an existing one only in case | 409 | `UserAdminControllerTest.duplicateEmailReturns409RegardlessOfCase` | Automated |
| TC-US-01f | Equivalence | Role `ADMIN`, `ENGINEER`, `VIEWER`; then an unknown role | 201 for each valid role; 400 for the unknown one | `UserAdminControllerTest.validRolesReturn201UnknownRoleReturns400` | Automated |
| TC-US-01g | State transition | Change a user's role, then reuse their old token | 401; their new login carries the new role | `UserAdminControllerTest.roleChangeIncrementsTokenVersionAndInvalidatesOldToken` | Automated |
| TC-US-01h | Negative | Creating a user and changing a role | Each writes one audit entry; the password never appears in it or in logs | `UserAdminControllerTest.createUserAndRoleChangeWriteAuditEntries` | Automated |
| TC-US-01i | Boundary value | The Users page form with a 7-character password | "Use at least 8 characters"; nothing sent | `UsersPage.test.tsx` | Automated |
| TC-US-01j | Equivalence (invalid) | The server answers 409 to a new member's email | The message shows under the email field | `UsersPage.test.tsx` | Automated |
| TC-US-01k | State transition | Pick a new role, cancel, then pick it again and confirm | Nothing is sent until confirmed; then one `PUT` with the new role | `UsersPage.test.tsx` | Automated |
| TC-US-01l | Boundary value | Password of 40 × `é`: 40 characters but 80 bytes | 400 naming `password`, not a 500 from BCrypt | `UserAdminControllerTest.passwordOverSeventyTwoBytesReturns400` | Automated |

### Service catalog (FR-14, US-05)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-14.1a | Equivalence | Valid service with targets for SEV1 to SEV4 | 201; the service can be chosen for incidents | `ServiceControllerTest.adminCreatesServiceWithAudit` | Automated |
| TC-FR-14.1b | Equivalence (invalid) | Targets missing for one severity | 400 naming the severity | `ServiceControllerTest.missingSeverityTargetIsRejected` | Automated |
| TC-FR-14.1c | Boundary value | Resolution target equal to the response target | Accepted | `DatabaseSchemaTest.slaTargetResolutionMayEqualResponse`; `ServiceControllerTest` | Automated (database); no API test yet |
| TC-FR-14.1d | Boundary value | Resolution target one minute below the response target | 400 | `DatabaseSchemaTest.slaTargetResolutionBelowResponseIsRejected`; `ServiceControllerTest.resolutionShorterThanResponseIsRejected` | Automated |
| TC-FR-14.1e | Boundary value | Response target of 0, then 1 minute | 0 rejected; 1 accepted | `DatabaseSchemaTest.slaTargetRejectsZeroResponse`; `ServiceControllerTest` | Automated (database); no API test yet |
| TC-FR-14.1f | Equivalence | Criticality `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`; then an unknown value | Valid values accepted; unknown gives 400 | `DatabaseSchemaTest.unknownCriticalityIsRejected`; `ServiceControllerTest` covers missing criticality | Automated (database); no API test for an unknown value |
| TC-FR-14.1g | Equivalence (invalid) | A second service with the same name | 409 | `DatabaseSchemaTest.duplicateServiceNameIsRejected`; `ServiceControllerTest.duplicateServiceNameIsRejected` | Automated |
| TC-FR-14.1h | Negative | Update a service's targets | One audit entry showing before and after | `ServiceControllerTest.adminUpdatesService` | Automated |
| TC-FR-14.1i | Equivalence | The services form with a resolution target below its response target | A field error; nothing sent | `ServicesPage.test.tsx` | Automated |

### Service dependencies and blast radius (FR-14.2, Issue #154)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-14.2a | Equivalence | Admin replaces dependencies with valid service IDs | 200 with replaced dependency list; database updated | `ServiceDependencyControllerTest.adminSuccessfullyReplacesDependencies` | Automated |
| TC-FR-14.2b | State transition | Replace dependency set with a subset of existing links | Previously linked services removed; only submitted IDs remain | `ServiceDependencyControllerTest.replacingDependenciesRemovesPreviousLinks` | Automated |
| TC-FR-14.2c | Negative | Service set to depend on itself | 400 Bad Request naming field `dependsOn` | `ServiceDependencyControllerTest.selfDependencyReturns400`, `DatabaseSchemaTest.serviceDependencyRejectsSelfDependency` | Automated |
| TC-FR-14.2d | Equivalence (invalid) | Referencing a nonexistent service ID | 400 Bad Request naming field `dependsOn` | `ServiceDependencyControllerTest.nonexistentReferencedServiceIdReturns400` | Automated |
| TC-FR-14.2e | Negative | Target service ID does not exist | 404 Not Found | `ServiceDependencyControllerTest.nonexistentTargetServiceReturns404` | Automated |
| TC-FR-14.2f | State transition | Update dependency set; then re-submit identical dependency set | 1 audit entry for actual change; no-op update produces 0 additional audit entries | `ServiceDependencyControllerTest.dependencyChangesAreAuditedAndNoopSkipped` | Automated |
| TC-FR-14.2g | Equivalence | Service map requested | 200 with `nodes` (id, name, criticality, health) and `edges` (from, to) | `ServiceDependencyControllerTest.serviceMapReturnsNodesWithExpectedFields` | Automated |
| TC-FR-14.2h | Equivalence | Service map dependency direction | Directed edge from dependent service to dependency service (`from` dependent `to` dependency) | `ServiceDependencyControllerTest.serviceMapReturnsEdgesWithCorrectDirection` | Automated |
| TC-FR-14.2i | Equivalence | A service with no monitor, a passing one, one failed once of three, and one failed three of three; plus a passing second monitor on the last | `UNKNOWN`, `OPERATIONAL`, `DEGRADED`, `DOWN`: the worst monitor wins | `ServiceDependencyControllerTest.healthComesFromTheMonitors` | Automated |
| TC-FR-14.2j | Equivalence | Blast radius for service with direct dependents | 200 returning direct dependents | `ServiceDependencyControllerTest.blastRadiusDirectDependents` | Automated |
| TC-FR-14.2k | Equivalence | Blast radius for service with transitive dependents (2+ levels) | 200 returning all direct and transitive dependents | `ServiceDependencyControllerTest.blastRadiusTransitiveDependents` | Automated |
| TC-FR-14.2l | State transition | Graph with dependency cycle (A -> B -> C -> A) queried for blast radius | Traversal terminates safely without infinite loop; target service excluded | `ServiceDependencyControllerTest.blastRadiusHandlesCyclesSafely` | Automated |
| TC-FR-14.2m | Boundary value | Multiple dependency paths to the same dependent (diamond graph) | Affected service returned at most once (no duplicates) | `ServiceDependencyControllerTest.blastRadiusReturnsEachAffectedServiceAtMostOnce` | Automated |
| TC-FR-14.2n | Negative | Blast radius for nonexistent service ID | 404 Not Found | `ServiceDependencyControllerTest.blastRadiusNonexistentServiceReturns404` | Automated |
| TC-FR-14.2o | Boundary value | Blast radius for service with zero dependents | 200 with empty list `[]` | `ServiceDependencyControllerTest.blastRadiusReturnsEmptyListWhenNoDependents` | Automated |
| TC-FR-14.2p | Decision table | Every role calls the three endpoints | Only an Admin may change dependencies; every role reads the map and the blast radius; no token gives 401 | `SecurityMatrixTest.endpointSecurityMatrix` | Automated |
| TC-FR-14.2q | Equivalence (invalid) | A body of `{}`, a misspelt field, or `dependsOn: null` | 400 naming `dependsOn`; the links stay as they were; `[]` still removes them all | `ServiceDependencyControllerTest.missingDependsOnIsRefused`, `emptyListRemovesEveryDependency` | Automated |
| TC-FR-14.2r | Equivalence | Another org's service, as the target or in `dependsOn`; the map | 404 or a field error; the map holds only the caller's services | `OrgIsolationTest` | Automated |

### Incidents (FR-02, FR-04.1)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-02.1a | Equivalence | Title, description, service, and severity all given | 201 with status OPEN | `IncidentControllerTest` | Automated |
| TC-FR-02.1b | Equivalence (invalid) | Each required field left out, one at a time | 400 naming that field; nothing saved | `IncidentControllerTest` | Automated |
| TC-FR-02.1c | Negative | The audit write fails during creation | No incident and no timeline entry saved | `IncidentCreationRollbackTest` | Automated |
| TC-FR-02.2a | Equivalence | Two incidents created one after the other | Different IDs and `INC-` references; reporter and time from the request | `IncidentControllerTest` | Automated |
| TC-FR-02.2b | Equivalence | List incidents | Newest first | `IncidentControllerTest` | Automated |
| TC-FR-04.1a | Equivalence | Severity `SEV1` to `SEV4`; then `SEV5` and blank | Valid ones accepted; others 400 | `IncidentControllerTest` | Automated |
| TC-FR-16.3a | Equivalence | Create an incident, then change the service's targets | The incident keeps the targets copied at creation | `IncidentTest` | Automated |
| TC-FR-02.1d | Equivalence | The incident form submitted with missing fields | Field errors shown; nothing sent | `IncidentsPage.test.tsx` | Automated |
| TC-FR-01.2e | Equivalence | A Viewer opens the app | No "Declare incident" button; `/incidents/new` refused | `IncidentsPage.test.tsx` | Automated |

### SLA clocks (FR-16): boundary values with a controlled clock

Target T is the copied target in minutes. Exceeding T is a breach; reaching it exactly is not.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-16.3b | Boundary value | Elapsed time T − 1 minute | Not breached | `SlaTest` | Automated |
| TC-FR-16.3c | Boundary value | Elapsed time exactly T | Not breached | `SlaTest` | Automated |
| TC-FR-16.3d | Boundary value | Elapsed time T + 1 second | Breached | `SlaTest` | Automated |
| TC-FR-16.4a | Equivalence | An incident open across a night and a weekend | All elapsed time counts | `SlaTest` | Automated |
| TC-FR-16.1a | Equivalence | A new incident | `responseDueAt` and `resolutionDueAt` are creation time plus each target | `IncidentTest` | Automated |

### Property-based checks: generated cases for the rules

jqwik (backend) and fast-check (frontend) generate the inputs, check a rule that must hold for all of them, and
shrink a failure to the smallest case. They add to the hand-picked boundaries above; they don't replace them.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-16.3g | Property-based (boundary) | 1,000 generated starts, targets (1 to 100,000 min), and elapsed times, negative ones included | Breached exactly when elapsed is over the target; at the due time itself, not breached; 1 ns later, breached | `SlaPropertyTest` | Automated |
| TC-FR-06.3b | Property-based (state transition) | All 49 (from, to) pairs, generated exhaustively | Legal exactly for the 8 pairs in AGENTS.md; nothing returns to OPEN or leaves CLOSED; every status can still reach CLOSED, and only RESOLVED goes straight to it | `TransitionPolicyPropertyTest` | Automated |
| TC-FR-15.2f | Property-based (equivalence) | 200 generated sets of non-overlapping shifts and windows, and a moment in each window | The coverage bar tiles the window with no hole, overlap, or two gaps in a row; at any moment it agrees with who gets a new incident (the shift, else the fallback) | `schedule.property.test.ts` | Automated |

### Append-only records (FR-08, FR-13)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-08.3a | Negative | Update or delete a timeline entry directly in the database | Rejected | `DatabaseSchemaTest.timelineEntryCannotBeUpdated`, `timelineEntryCannotBeDeleted` | Automated |
| TC-FR-08.3b | Negative | Truncate the timeline or the audit log | Rejected | `DatabaseSchemaTest.timelineCannotBeTruncated`, `auditLogCannotBeTruncated` | Automated |
| TC-FR-13a | Negative | Update or delete an audit entry | Rejected | `DatabaseSchemaTest.auditEntryCannotBeUpdated`, `auditEntryCannotBeDeleted` | Automated |
| TC-FR-13b | Integration | `AuditService.record` inside a transaction that rolls back | The audit entry is rolled back too; outside a transaction it throws | `AuditServiceTest` | Automated |
| TC-FR-13c | Integration | Save an on-call schedule that adds or removes a shift, or changes the fallback contact | One `ON_CALL_SCHEDULE_UPDATED` entry naming the actor, the service, and each change | `OnCallServiceTest` (four cases), `ServiceOnCallControllerTest.updateScheduleRecordsAuditEntry` | Automated |
| TC-FR-13d | Equivalence | Save the same schedule again, its shifts in another order | No audit entry | `OnCallServiceTest.unchangedScheduleProducesZeroAuditEntries`, `ServiceOnCallControllerTest.updateScheduleRecordsAuditEntry` | Automated |
| TC-FR-13e | Integration | The save is rejected, or its audit entry fails | Nothing changes: no entry, and the old schedule stays | `OnCallServiceTest.scheduleValidationFailureLeavesNoAuditEntry`, `auditFailureRollsBackScheduleChanges` | Automated |

---

## Sprint 2

### Tools and alert intake (FR-03.1, US-02, D31, D32)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-03.1a | Equivalence | Register a tool | The token is shown once; later reads never return it; only its hash is stored | `ToolControllerTest` | Automated |
| TC-FR-03.1b | Equivalence | An alert with a valid token and all required fields | Accepted | `AlertWebhookTest` | Automated |
| TC-FR-03.1c | Equivalence (invalid) | Missing token, wrong token, revoked token | 401; nothing created | `AlertWebhookTest` | Automated |
| TC-FR-03.1d | Equivalence (invalid) | Each required field left out | 400; nothing created | `AlertWebhookTest` | Automated |
| TC-NFR-04.2a | Negative | Register a tool and send alerts while capturing the logs | The token never appears in the logs | `AlertWebhookTest` | Automated |
| TC-US-02a | Negative | Register a tool, copy its token, then close the dialog | The token is gone from the page; opening the dialog again starts a new registration | `ToolsPage.test.tsx` | Automated |
| TC-US-02b | State transition | Revoke a token: cancel the confirmation, then confirm it | Nothing is sent on cancel; one revoke request on confirm | `ToolsPage.test.tsx` | Automated |

### Rate limits (NFR-04.4, D42): boundary values

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-NFR-04.4a | Boundary value | The 5th login attempt within a minute for one IP and username | Answered normally | `RateLimitTest` | Automated |
| TC-NFR-04.4b | Boundary value | The 6th attempt in the same minute | 429 with `Retry-After` | `RateLimitTest` | Automated |
| TC-NFR-04.4c | Boundary value | The next attempt after the minute has passed | Answered normally again | `RateLimitTest` | Automated |
| TC-NFR-04.4d | Equivalence | Another username from the same IP, while the first is limited | Not limited | `RateLimitTest` | Automated |
| TC-NFR-04.4e | Boundary value | Webhook calls for one tool token just under and just over its limit | Under passes; over gets 429 | `RateLimitTest` | Automated |

### Deduplication and grouping (FR-03.2 to FR-03.4): decision table

| Rule | Same source and event ID seen before? | Same content? | Correlation key given? | Key matches an active incident on that service? | Expected |
| --- | --- | --- | --- | --- | --- |
| R1 | Yes | Yes | – | – | The existing result is returned; nothing new is created |
| R2 | Yes | No | – | – | 409; nothing changes |
| R3 | No | – | Yes | Yes | Linked to that incident with a timeline entry; neither clock resets |
| R4 | No | – | Yes | Only a RESOLVED or CLOSED one | A new incident |
| R5 | No | – | Yes | No | A new incident |
| R6 | No | – | No | – | A new incident |

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-03.2a | Decision table | R1 and R2 | As in the table | `AlertWebhookTest.repeatedEventWithSameCanonicalContent_isIdempotent`, `repeatedEventWithChangedPayload_returnsConflict` | Automated |
| TC-FR-03.3a | Decision table | R3 | As in the table | `AlertWebhookTest.alertsWithSameSourceServiceAndCorrelationKey_shareActiveIncident`; `AlertGroupingTest.joiningAnIncidentLeavesItsClocksAlone` | Automated |
| TC-FR-03.4a | Decision table | R4, R5, and R6 | As in the table | `AlertGroupingTest.aKeyMatchingOnlyAFinishedIncidentOpensANewOne`; `AlertWebhookTest` (different source, different service, no key) | Automated |
| TC-FR-03.2b | Concurrency | The same event sent twice at the same moment | One alert row; one incident | `AlertGroupingTest.sameEventTwiceAtOnceMakesOneAlertAndOneIncident` | Automated |
| TC-FR-03.3b | Concurrency | Two different events with the same key at the same moment | One incident containing both | `AlertGroupingTest.twoEventsWithOneKeyAtOnceShareOneIncident` | Automated |
| TC-FR-03.2c | Concurrency | The same source and event ID for two services at the same moment | One is accepted; the other gets 409, not 500 | `AlertGroupingTest.oneEventForTwoServicesAtOnceGets409` | Automated |

### On-call (FR-15, FR-05.1): boundary values

Shift A runs 09:00 to 17:00, followed by a gap until shift B starts at 18:00.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-15.2a | Boundary value | An incident created at 09:00:00 | Assigned to A | `OnCallServiceTest` | Automated |
| TC-FR-15.2b | Boundary value | Created at 16:59:59 | Assigned to A | `OnCallServiceTest` | Automated |
| TC-FR-15.2c | Boundary value | Created at 17:00:00 | Not A: the fallback contact, since it falls in the gap | `OnCallServiceTest` | Automated |
| TC-FR-15.2d | Equivalence | Created at 17:30, in the gap | The fallback contact | `OnCallServiceTest` | Automated |
| TC-FR-15.1a | Equivalence (invalid) | A shift overlapping an existing one | 400; adjacent shifts are allowed | `OnCallServiceTest` | Automated |
| TC-FR-15.1b | Equivalence (invalid) | The On-call page form with a shift overlapping an existing one | The error shows on the form; nothing sent | `SchedulesPage.test.tsx` | Automated |
| TC-FR-15.1c | Concurrency | Two schedule saves from the same version at once (#296) | The second waits for the first's lock, then gets 409; the first's schedule stays, at version 1, never a mix of both | `OnCallServiceTest.concurrentScheduleSavesDoNotMix` | Automated |
| TC-FR-15.1d | Concurrency | Add a shift while the fallback save is still pending | Add waits; it then sends the saved fallback, so neither change undoes the other (NFR-11.2) | `ServiceSchedule.test.tsx` | Automated |
| TC-FR-15.1e | Concurrency | Save a schedule from a copy loaded before another Admin's save (#296) | 409 "Someone else changed this schedule; reload to see their changes"; the saved schedule and its version are unchanged | `ServiceOnCallControllerTest.aStaleSaveIsRefused` | Automated |
| TC-FR-15.1f | Negative | Save a schedule without `expectedVersion` | 400 on `expectedVersion`; nothing saved | `ServiceOnCallControllerTest.aSaveWithoutAVersionIsRefused` | Automated |
| TC-FR-15.1g | Concurrency | The On-call page saves, and the server answers 409 | The request carried the loaded version; the message shows and the schedule reloads with the other Admin's change | `ServiceSchedule.test.tsx` (on a conflict shows the message and reloads) | Automated |
| TC-FR-15.2e | Boundary value | The On-call page at a shift's first moment, one second before its end, and at its end | "On call now" matches the server's rule: start inclusive, end exclusive | `schedule.test.ts` | Automated |
| TC-FR-05.1a | Equivalence | Any assignment at creation | The assignment is on the timeline, and the assignee is notified | `OnCallServiceTest`; `NotificationTest.tcFr07_1a_assignedIncidentCreatesUnreadNotificationForAssignee` | Automated |

### Notifications (FR-07.1, D33)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-07.1a | Equivalence | An incident is assigned | The assignee has one unread notification | `NotificationTest.tcFr07_1a_assignedIncidentCreatesUnreadNotificationForAssignee` | Automated |
| TC-FR-07.1b | Negative | Another user requests that notification | 404; they never see it | `NotificationTest.tcFr07_1b_userIsolationCannotAccessOtherUsersNotification` | Automated |
| TC-FR-07.1c | Equivalence | Mark it as read | The unread count goes down by one | `NotificationTest.tcFr07_1c_markAsReadDecrementsUnreadCount` | Automated |
| TC-FR-07.1d | Equivalence | The bell with 1, 0, and 12 unread notifications | "1"; no count; "9+", and the label says how many | `NotificationBell.test.tsx` | Automated |
| TC-FR-07.1e | State transition | Open an unread notification, then a read one | One mark-read request for the unread one, none for the read one; each goes to its incident | `NotificationBell.test.tsx` | Automated |
| TC-FR-07.8a | Negative | The change that caused the notification rolls back | No notification is left | `NotificationTest.tcFr07_8a_transactionRollbackCleansUpNotification` | Automated |
| TC-FR-07.8b | Logging | RabbitMQ refuses outbox events for the same reason on two passes (#296) | One WARN line, the rest at DEBUG; the events stay PENDING | `OutboxRelayPublishTest.theSameRefusalOnTwoPassesWarnsOnce` | Automated |
| TC-FR-07.8c | Logging | The refusal reason changes, then events go through again | A new WARN for the new reason; one INFO line when the relay recovers, none while it keeps working | `OutboxRelayPublishTest` (different refusal, recovery, no recovery) | Automated |

### Monitors and heartbeats (FR-22, D29): boundary values

The monitor raises an alert after N = 3 consecutive failures.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-22.1a | Boundary value | 2 failures in a row | Nothing raised | `MonitorCheckTest.twoFailuresRaiseNothing` (Testcontainers) | Automated |
| TC-FR-22.1b | Boundary value | 3 failures in a row | One alert and one incident | `MonitorCheckTest.thirdFailureRaisesOneAlertAndOneIncident` (Testcontainers) | Automated |
| TC-FR-22.1c | Boundary value | A 4th failure | No second alert | `MonitorCheckTest.fourthFailureAddsNoSecondAlert` (Testcontainers) | Automated |
| TC-FR-22.1d | Equivalence | Fail, fail, pass, fail | Nothing raised: the count restarts | `MonitorCheckTest.passingCheckRestartsTheCount` (Testcontainers) | Automated |
| TC-FR-22.2a | State transition | The service recovers | The alert is updated and a timeline entry added | `MonitorCheckTest.recoveryUpdatesTheAlertAndTheTimeline` (Testcontainers) | Automated |
| TC-FR-22.3a | State transition | After recovery | The incident stays open until a person resolves it | `MonitorCheckTest.recoveryLeavesTheIncidentOpen` (Testcontainers) | Automated |
| TC-FR-22.1e | Boundary value | A monitor interval of 29 seconds, and of 30 | 29 is refused with a field error; 30 is accepted | `MonitorControllerTest.intervalBoundary` | Automated |
| TC-FR-22.1f | Negative | A monitor URL on our own network: loopback, private ranges, `169.254.169.254`, IPv6 local | Refused on save with a field error, and never contacted by a check | `MonitorTargetGuardTest`, `HttpProbeTest.refusedTargetIsNotContacted`, `MonitorControllerTest.internalUrlIsRefused` | Automated |
| TC-FR-22.1g | State transition | A monitor in an outage is moved to another service | The count starts again; the new service gets its own alert at the threshold; its pass does not recover the old service's alert | `MonitorCheckTest.movingToAnotherServiceStartsAfresh` (Testcontainers) | Automated |
| TC-FR-22.1h | Boundary value | A target that answers at once and then keeps sending its body | The check ends with the status, well within its 10-second deadline | `HttpProbeTest.streamingBodyDoesNotHoldTheCheck` | Automated |
| TC-FR-22.1i | Equivalence | Monitors page with a healthy and a down monitor | Each shows its real state (Up; Down since …); no uptime bars or figures are invented; a Viewer has no New monitor button | `MonitorsPage.test.tsx` | Automated |
| TC-FR-22.1l | Equivalence | Create a heartbeat | Its ping URL is a full address under `APP_PUBLIC_URL`, ready to paste into a scheduler | `HeartbeatControllerTest.createReturnsTheHeartbeatAndAuditsIt` | Automated |
| TC-FR-22.1j | Boundary value | Monitor form: an `ftp://` URL and a 10-second interval, then a URL the server refuses | Both are refused before the request with the server's own messages; the server's URL error shows on the URL field; create and edit send the server's body | `MonitorsPage.test.tsx` | Automated |
| TC-FR-22.1k | Negative | A monitor host that passes the check, then resolves to this machine when the check connects (DNS rebinding) | Refused at connect; the target is never contacted | `HttpProbeTest.reboundNameIsRefusedWhenConnecting`, `GuardedDnsResolverTest` | Automated |
| TC-HBa | Boundary value | A ping 1 second before due time plus grace | Nothing raised | `HeartbeatTest` | Automated |
| TC-HBb | Boundary value | No ping by due time plus grace | An alert is raised | `HeartbeatTest` | Automated |
| TC-HBc | Equivalence | Heartbeats page: on time, late, missed, waiting, paused | Each status is read from the job's own fields; a missed job is named at the top; no sample data | `HeartbeatsPage.test.tsx` | Automated |
| TC-HBd | State transition | Pause a heartbeat with an active alert, send a valid ping, then run the overdue worker past its new deadline | The ping is recorded, the alert is recovered and detached, one MONITOR_RECOVERED timeline entry is written, and the paused heartbeat raises no new alert | `HeartbeatTest.aPausedHeartbeatStillAcceptsAPingAndRecoversItsAlert` | Passed (2026-12-03, 06c8b95) |

---

## Sprint 3

### Incident lifecycle (FR-06): state transition table

Rows are the current status, columns the requested one. ✓ is accepted; every ✗ is rejected with the
incident unchanged. OPEN → ACKNOWLEDGED happens only through acknowledgement.

| From \ To | OPEN | ACKNOWLEDGED | INVESTIGATING | IDENTIFIED | MONITORING | RESOLVED | CLOSED |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OPEN | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| ACKNOWLEDGED | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| INVESTIGATING | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| IDENTIFIED | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| MONITORING | ✗ | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ |
| RESOLVED | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| CLOSED | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

8 accepted pairs and 41 rejected ones, including the 7 self-transitions.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-06.3a | State transition | Each of the 8 ✓ pairs | `TransitionPolicy.isLegal` returns true | `TransitionPolicyTest` (parameterized) | Automated |
| TC-FR-06.4a | State transition | Each of the 41 ✗ pairs | `TransitionPolicy.isLegal` returns false | `TransitionPolicyTest.tcFr06_4a_illegalTransitionsRejected` | Automated |
| TC-FR-06.4b | Negative | A change sent with a stale incident version | 409; nothing changes | `IncidentStatusTest` | Automated |
| TC-FR-06.4c | Negative | An Engineer requests OPEN → RESOLVED with the current version and a recovery note | 409, incident remains OPEN and the timeline retains the same entries | `IncidentStatusTest.illegalTransition_returns409_incidentUnchanged` | Passed (2026-12-03, 06c8b95) |
| TC-FR-06.1a | Scenario | Walk OPEN through to CLOSED on the normal path | Every status saved and shown | `IncidentStatusTest` | Automated |

### Acknowledgement (FR-06, FR-07.4, FR-16.2, US-08)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-US-08a | Equivalence | Acknowledge an OPEN incident | ACKNOWLEDGED; the acknowledger becomes the assignee | `AcknowledgeTest` | Automated |
| TC-FR-16.2a | Equivalence | Acknowledge at minute 10 | The response clock stops at 10; the resolution clock keeps running | `AcknowledgeTest` | Automated |
| TC-US-08b | Equivalence (invalid) | Acknowledge an incident that isn't OPEN | 409 | `AcknowledgeTest` | Automated |
| TC-US-08c | Concurrency | Two people acknowledge at the same moment | One gets 200, the other 409 | `AcknowledgeRaceTest` (Testcontainers) | Automated |
| TC-ACK-OWNER | Scenario | A is assigned; escalation notifies B; B acknowledges first | B becomes the assignee; escalation alone never changed it | `AcknowledgeTest` | Automated |

### Severity (FR-04.2)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-04.2a | Equivalence | Change the severity with a reason | Saved, with actor and reason on the timeline; SLA targets unchanged | `SeverityChangeTest` | Automated |
| TC-FR-04.2b | Equivalence (invalid) | Change it with no reason | 400; nothing changes | `SeverityChangeTest` | Automated |

### Escalation (FR-07.3 to FR-07.7): decision table

| Rule | Status OPEN? | Acknowledged? | Deadline passed? | Another level left? | Expected |
| --- | --- | --- | --- | --- | --- |
| E1 | Yes | No | Yes | Yes | Notify the next level; timeline entry; version increases; assignee unchanged |
| E2 | Yes | No | No | – | Nothing |
| E3 | Yes | Yes | – | – | Nothing |
| E4 | No (e.g. RESOLVED) | – | – | – | Nothing |
| E5 | Yes | No | Yes | No | Notify the fallback once; the incident stays OPEN and can still be acknowledged |

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-07.3a | Decision table | E1 | As in the table | `EscalationIntegrationTest.tcFr07_3a_ruleE1_notifiesNextLevelAndIncrementsVersionAndAssigneeUnchanged` | Automated |
| TC-FR-07.3b | Equivalence | The Escalation policies page as a Viewer | The levels in paging order, with when each is paged, then the fallback contact; no form | `EscalationPage.test.tsx` | Automated |
| TC-FR-07.3c | State transition | An Admin moves a level up, removes one, adds one, and saves | One `PUT` with the levels numbered 1, 2 in their new order; the last level can't be removed | `EscalationPage.test.tsx` | Automated |
| TC-FR-07.3d | Boundary value | A wait of 0 minutes, and a level with no contact | Field errors; nothing sent | `EscalationPage.test.tsx` | Automated |
| TC-FR-07.7a | Decision table | E2, E3, and E4 | Nothing is sent or saved | `EscalationIntegrationTest.tcFr07_7a_rulesE2_E3_E4_nothingSentOrSavedWhenIneligible` | Automated (incident state set as a test fixture) |
| TC-FR-07.5a | Decision table | E5 | As in the table | `EscalationIntegrationTest.tcFr07_5a_ruleE5_notifiesFallbackOnceAndIncidentStaysOpen` | Automated |
| TC-FR-07.6a | Integration | Restart with an overdue step | The step runs once; the next level gets its full waiting time | `EscalationIntegrationTest.tcFr07_6a_restartWithOverdueStepRunsOnceAndGivesFullWaitToNextLevel`; `workerEscalatesOverdueTaskAndCommits` | Automated |
| TC-FR-07.4a | Concurrency | Escalation and acknowledgement at the same moment, in both orders | The loser rolls back; no escalation after an accepted acknowledgement | `EscalationIntegrationTest.tcFr07_4a_concurrency_escalationRacingAcknowledgement` | Automated (commit ordering and version race at the database boundary) |
| TC-D24a | Integration | A PENDING notification event and an older legacy escalation event, with RabbitMQ running | `settle.email` receives the notification payload, routing key and message id. The notification becomes SENT and the legacy row stays untouched | `OutboxRelayTest.aPendingEventIsPublishedConsumedAndMarkedSent` | Automated |
| TC-D24b | Equivalence | Two PENDING events | They leave oldest first | `OutboxRelayTest.eventsLeaveOldestFirst` | Automated |
| TC-D24c | Negative | RabbitMQ does not confirm an event | It stays PENDING for the next pass | `OutboxRelayTest.anEventTheBrokerDoesNotConfirmStaysPending` | Automated |
| TC-D24d | Negative | RabbitMQ confirms an event no queue is bound for | It stays PENDING, not SENT | `OutboxRelayTest.anEventNoQueueTakesStaysPending` (Testcontainers) | Automated |

### Email notifications (FR-07.2, D47, issue #314)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-07.2a | Integration | An incident notification commits and Resend accepts it | The relay marks the event SENT and the worker sends one email to the bell recipient with the incident reference, severity and link | `EmailDeliveryTest.sendsOneEmailToTheBellRecipient` | Automated |
| TC-FR-07.2b | Negative | The provider answers 500 | Three attempts, then one FAILED delivery and a dead letter in `settle.email.failed` | `EmailDeliveryTest.exhaustsRetriesAndRecordsFailure` | Automated |
| TC-FR-07.2c | Idempotency | RabbitMQ delivers the same message ID twice | Only one email is sent for that message ID | `EmailDeliveryTest.duplicateMessageDoesNotSendAgain` | Automated |
| TC-FR-07.2d | Configuration | `RESEND_API_KEY` is blank | The worker acknowledges and records SKIPPED without making an HTTP request | `EmailDisabledTest.blankKeyConsumesWithoutAnHttpCall` | Automated |
| TC-FR-07.2e | Rollback | Roll back the transaction that created the notification | Neither notification nor outbox event remains. No email is sent | `EmailDeliveryTest.rollbackDiscardsTheNotificationAndOutboxEvent` | Automated |
| TC-FR-07.2f | Security | The stub puts the recipient address and key in a failing response | Failure is visible in logs without either value | `EmailDeliveryTest.exhaustsRetriesAndRecordsFailure` | Automated |
| TC-FR-07.2g | Security | A notification in an org that isn't in `MAIL_ALLOWED_ORGS` | SKIPPED with no call to Resend; the bell still shows it | `EmailNotAllowedTest.anOrgOffTheAllowlistIsSkippedWithoutAnHttpCall` | Automated |
| TC-FR-07.2h | Boundary value | Resend answers the headers at once and then stalls the body | The send fails at its deadline (1 s in the test), so the only email consumer never waits on one provider | `ResendEmailClientTest.aProviderThatStallsAfterTheHeadersIsCutOffAtTheDeadline` | Automated |

### Reassignment and roles (FR-05.2 to FR-05.5, D39)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-05.3a | Equivalence | Reassign an incident | The new owner is notified; the timeline shows from, to, by, and when; no clock restarts | `ReassignTest`, `ReassignRaceTest` | Automated |
| TC-FR-05.3b | Negative | Two screens load an incident; one reassigns it, then the other reassigns it with the version it loaded (NFR-11.2) | 409; the first reassignment stands. A request without `expectedVersion` gets 400 | `ReassignTest` | Automated |
| TC-FR-05.4a | Equivalence | Assign or transfer the Comms or Ops role | On the timeline with actor and time | `IncidentRoleTest`, `IncidentRoleRaceTest` | Automated |
| TC-FR-05.4b | Negative | Give the Lead role through `PUT /roles` | 400 naming `PUT /assignee`: the Lead is the assignee (D39); nothing saved | `IncidentRoleTest` | Automated |
| TC-FR-05.4c | Negative | A role change sent with the version from before another change committed (NFR-11.2) | 409; nothing saved | `IncidentRoleTest` | Automated |
| TC-FR-01.3a | Negative | A user with an incident role calls an Admin-only endpoint | 403: the role gives no admin rights | `IncidentRoleTest` | Automated |
| TC-FR-05.5a | Equivalence | One person holds two roles on a SEV2, then on a SEV4 | A warning on the SEV2; none on the SEV4; both saved | `IncidentRoleTest` | Automated |
| TC-FR-05.5b | Equivalence | Reassign a SEV2 incident to the person who holds Comms | The response warns that they hold Lead and Comms, and the incident's GET keeps showing it | `IncidentRoleTest` | Automated |
| TC-FR-05.3c | Role-based access | An Engineer reassigns an incident, gives a role, or sets a follow-up's owner | Every enabled member of the org can be picked (from `GET /api/members`: id and display name only, no email or role, no disabled members); the current Lead is not offered as the new Lead | `MemberDirectoryControllerTest`, `IncidentActions.test.tsx`, `PostmortemPage.test.tsx` | Automated |
| TC-FR-05.3d | Negative | The member list cannot be loaded (a backend still deploying) | The picker offers only yourself; the action still works | `IncidentActions.test.tsx`, `PostmortemPage.test.tsx` | Automated |

### Comments and corrections (FR-08, FR-09)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-09.1a | Concurrency | Two people comment at the same moment; comment and correction text at and over 5,000 characters | Both comments saved; the incident version is unchanged; 5,000 accepted and 5,001 rejected | `CommentConcurrencyTest.twoConcurrentCommentsArePersistedWithoutChangingIncidentVersion`; `IncidentControllerTest.commentsDoNotChangeIncidentVersion`, `commentAndCorrectionEnforce5000CharacterLimit` (Testcontainers) | Automated |
| TC-FR-08.3c | Equivalence | Correct an entry | A new linked entry; the original is unchanged | `IncidentControllerTest.correctionAddsLinkedEntryAndLeavesOriginalUnchanged` (Testcontainers) | Automated |
| TC-FR-09.2a | Equivalence | Comment on a CLOSED incident | Accepted; the incident stays CLOSED | `IncidentControllerTest.commentsAreAllowedOnClosedIncidents` (Testcontainers) | Automated |
| TC-FR-09.2b | Negative | A Viewer or a caller with no token comments | 403 or 401 | `SecurityMatrixTest.endpointSecurityMatrix`; `IncidentControllerTest.commentsDoNotChangeIncidentVersion` (Testcontainers) | Automated |

### Checks from several locations (D35, D36): boundary values on failing locations and checks in a row

The rules are Grafana alert rules, so a to f are checked by hand with the demo shop's fault switches, with a screenshot of each in the pull request; g is automated. The checks run from 2 locations (D35 allows 2 or 3), so "2 of 2" is the smallest failing set that counts.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-D36a | Boundary value | 1 of 2 locations failing, for 3 checks | Operational; nothing raised | Grafana alert rule, by hand | Manual |
| TC-D36b | Boundary value | 2 of 2 failing, for 1 check | Operational; nothing raised | Grafana alert rule, by hand | Manual |
| TC-D36c | Boundary value | 2 of 2 failing, for 2 checks in a row | Down; one critical alert | Grafana alert rule, by hand | Manual |
| TC-D36d | Boundary value | 2 of 2 slower than the limit, for 2 checks | Operational; nothing raised | Grafana alert rule, by hand | Manual |
| TC-D36e | Boundary value | 2 of 2 slower than the limit, for 3 checks in a row | Degraded; one warning alert | Grafana alert rule, by hand | Manual |
| TC-D36f | Boundary value | 2 of 2 failing, still failing at the next evaluation | Still Down; no second alert | Grafana alert rule, by hand | Manual |
| TC-D36g | Equivalence | Grafana posts the same firing alert again | Counted once; one incident | `GrafanaAlertIntakeTest.sameFiringAlertPostedTwiceIsCountedOnce` (Testcontainers) | Automated |

### Demo-shop scenario table (Issue #64)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-AI-64a | Equivalence | Load `scenarios.yaml` | File exists, has `schema_version: 1`, a `scenarios` list, all 5 switches, every required field, and machine-readable `log_patterns` and nullable `deploy_event` | `test_scenarios.py` | Automated |
| TC-AI-64b | Negative | Checkout while the fulfillment queue is full, or fills during payment | 503 and `checkout.failed`; no payment taken when full beforehand | `test_services.py` | Automated |
| TC-AI-64c | Boundary value | The oldest order leaves while a newer one waits | Queue lag is the newer order's wait | `test_queue.py` | Automated |

### Recorded demo-shop telemetry for the five scenarios (Issue #142)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-AI-142a | Equivalence | Every scenario in `scenarios.yaml` has a recording fixture | Recording exists with `logs.jsonl`, `metrics.json`, `deploy_events.json`, `metadata.json`, under 1 MB | `test_recordings.py::test_every_scenario_has_a_recording` | Automated |
| TC-AI-142b | Equivalence | Each recording fault window shows expected changes | SCN-01 latency spikes, SCN-02 error rate rises, SCN-03 deploy event, SCN-04 queue depth grows, SCN-05 cert expires | `test_recordings.py` | Automated |

### AI SRE tool loop on demo data (Issue #91, FR-18.2)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-AI-91a | Scenario | Multi-step investigation with registered evidence tools | 200 with `status: completed`, verified hypotheses, and citations | `test_agent_loop.py::test_successful_multi_step_investigation_loop` | Automated |
| TC-AI-91b | Boundary value | Investigation loop exceeding step limit (N = 3) | Halts with `status: step_limit_exceeded`, `steps_taken == 3` | `test_agent_loop.py::test_step_limit_enforcement` | Automated |
| TC-AI-91c | Boundary value | Investigation loop exceeding wall-clock deadline | Halts with `status: timeout` | `test_agent_loop.py::test_wall_clock_timeout_enforcement` | Automated |
| TC-AI-91d | Boundary value | Cumulative tokens exceeding max budget | Halts with `status: token_budget_exhausted` | `test_agent_loop.py::test_token_budget_enforcement` | Automated |
| TC-AI-91e | Negative | Hypotheses citing fabricated/unknown evidence IDs | Unsupported hypotheses discarded; only verified citations retained | `test_agent_loop.py::test_dropping_hypotheses_when_evidence_fabricated` | Automated |
| TC-AI-91f | Negative | Tool call to unknown or unregistered tool name | Rejected safely with error description without crashing loop | `test_agent_loop.py::test_tool_registry_rejects_unknown_tool` | Automated |
| TC-AI-91g | Negative | Investigation where no evidence is found | Returns `status: no_evidence` and `hypotheses: []` | `test_agent_loop.py::test_empty_evidence_and_no_hypotheses` | Automated |
| TC-AI-91h | Integration | HTTP call to `POST /investigate` with an evidence bundle | 200 with `aiGenerated: true`, evidence, and hypotheses | `test_agent_loop.py::test_api_investigate_successful` | Automated |
| TC-AI-91i | Negative | The final answer's summary or reasoning is not text; a hypothesis is null or has a NaN confidence | No 500; reasoning left out; those hypotheses dropped (NFR-12.2) | `test_agent_robustness.py` | Automated |
| TC-AI-91j | Boundary value | A provider that keeps answering past the deadline; a budget of 100 tokens | Stopped at the deadline with `status: timeout`; each turn may generate only the tokens left | `test_agent_robustness.py` | Automated |
| TC-AI-91k | Equivalence | Metric anomalies for one incident's time range, a range with none, and a time that is not one | Only that scenario's evidence; nothing; refused | `test_agent_robustness.py` | Automated |
| TC-AI-91l | Negative | `POST /investigate` without `evidenceBundle` | 422 naming `evidenceBundle`; a live incident is never investigated on the demo-shop recordings | `test_agent_loop.py::test_api_investigate_refuses_a_request_without_evidence` | Automated |

### Metric-baseline and deploy-window evidence (Issue #93)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-AI-93a | Equivalence | Compare metric values against baseline levels (e.g. error rate, latency, queue depth, cert expiry) | Correct anomaly ratio, deviation delta, severity classification, and PromQL Grafana Explore URL | `test_metric_baseline.py` | Automated |
| TC-AI-93b | Boundary value | Deploys in lookback window (default 2h), on window boundaries, and outside window | Recent deploys returned with `minutes_before_incident`; outside excluded | `test_deploy_window.py` | Automated |
| TC-AI-93c | Scenario | Service dependency deploys and rollback detection | Dependencies included when requested with `relevance: dependency`; rollbacks flagged | `test_deploy_window.py` | Automated |

## Sprint 4

The service map API (#154) brings its own cases in its pull request (#180).

### Orgs and sign-up (FR-01.4 to FR-01.6, D48)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-01.4a | Equivalence | Sign up with an email, password, name, and org name | 201; the org exists with a slug, the person is its Admin, and the response carries a token | `SignupControllerTest` | Automated |
| TC-FR-01.4b | Negative | Sign up with an email that exists, in another case | 409; nothing created | `SignupControllerTest` | Automated |
| TC-FR-01.4c | Equivalence | Two orgs with the same name | Slugs `same` and `same-2` | `SignupControllerTest`, `SlugsTest` | Automated |
| TC-FR-01.4d | Boundary | The sixth sign-up in a minute from one address | 429 | `SignupControllerTest` | Automated |
| TC-FR-01.4e | Equivalence | Sign in by email, in any case; the token | 200; the token carries the org; the role comes from the membership | `AuthControllerTest` | Automated |
| TC-FR-01.4f | Negative | Unknown email, wrong password, disabled membership | The same 401 "Invalid email or password" | `AuthControllerTest` | Automated |
| TC-FR-01.5a | Negative | Every endpoint with an id, called with another org's ids | 404, never 403, never the other org's data | `OrgIsolationTest` | Automated |
| TC-FR-01.5b | Negative | A body naming another org's service or people (owner, responder, fallback contact) | 400 or 404; nothing saved | `OrgIsolationTest` | Automated |
| TC-FR-01.5c | Equivalence | Every list, the audit log included | Only the caller's org's rows | `OrgIsolationTest`, `UserAdminControllerTest` | Automated |
| TC-FR-01.5d | Equivalence | Queries and `findById` in two orgs | Each org sees only its rows | `TenantFilteringTest` | Automated |
| TC-FR-01.5e | Equivalence | An alert sent with another org's tool token; overdue escalations in two orgs | Each lands in, and escalates in, its own org | `AlertWebhookOrgTest`, `EscalationWorkerOrgTest` | Automated |
| TC-FR-01.5f | Equivalence | Two orgs declare incidents | Each numbers from INC-1 | `IncidentNumberingTest` | Automated |
| TC-FR-01.5g | Equivalence | Migrating a database with users and services | Everything moves into "Dev org"; emails become `<username>@settle.local` | `OrganizationsMigrationTest` | Automated |
| TC-FR-01.6a | Equivalence | An Admin adds a member by email | 201 with the role; the member is in the Admin's org | `UserAdminControllerTest` | Automated |
| TC-FR-01.6b | Boundary | Demote the last enabled Admin | 409 "An org needs at least one Admin" | `UserAdminControllerTest`, `UserAdminServiceTest` | Automated |
| TC-FR-01.6c | Negative | Change the role of someone in another org | 404 | `UserAdminControllerTest` | Automated |
| TC-FR-01.6d | Concurrency | Two Admins demote each other at the same moment | The second waits for the first, then gets 409; one Admin remains | `LastAdminRaceTest` | Automated |
| TC-FR-01.6e | State transition | Disable a member, reuse their token, log in; enable them, log in | 401 and 401 while disabled; login works once enabled; the old token stays dead | `UserAdminControllerTest` | Automated |
| TC-FR-01.6f | Negative | An Admin disables their own account | 409 "You can't disable your own account" | `UserAdminControllerTest` | Automated |
| TC-FR-01.6g | Equivalence | Disable, disable again, enable, enable again | One `USER_DISABLED` and one `USER_ENABLED` audit entry; repeats change nothing | `UserAdminControllerTest` | Automated |
| TC-FR-01.6h | Concurrency | Two Admins disable each other at the same moment | The second waits for the first, then gets 409; one enabled Admin remains | `LastAdminRaceTest` | Automated |
| TC-FR-01.6i | Decision table | An Admin's member list: another member's row, their own row, a disabled member | Disable and Enable send nothing until confirmed; no Disable on your own row; a disabled member is marked; the server's 409 shows in the dialog | `UsersPage.test.tsx` | Automated |
| TC-FR-01.6j | Concurrency | An Admin is disabled, or demoted, while their own request waits for the org lock | 403; their request changes nothing | `LastAdminRaceTest` | Automated |
| TC-FR-01.4h | Concurrency | A slug or an email taken between the check and the insert | A taken slug is looked for again (up to 3 times); a taken email is 409 | `SignupServiceTest` | Automated |
| TC-FR-01.5h | Equivalence | Alert inbox in an org whose incident ids differ from its numbers | Each alert shows its incident's reference (INC-1), not its id | `AlertGroupingTest`, `AlertsPage.test.tsx` | Automated |
| TC-FR-01.4g | Equivalence | Sign-up page and sign in by email | The org is created and the app opens; the header shows the org; a taken email shows on its field; sign-in posts `email` | `SignupPage.test.tsx`, `LoginPage.test.tsx`, `TopBar.test.tsx` | Automated |

### Profile (FR-01.7, D51)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-01.7a | Equivalence | Read the profile of a password account and of a Google-only account | Name, email, `hasPassword` true and no providers; `hasPassword` false and `google` | `ProfileControllerTest` | Automated |
| TC-FR-01.7b | Equivalence | A Viewer renames themselves, with spaces around the name | 200 with the trimmed name; `/api/auth/me` shows it; the token version is unchanged; one `USER_RENAMED` audit entry, in their own org only; the page shows the new name at once | `ProfileControllerTest`, `OrgIsolationTest`, `ProfilePage.test.tsx` | Automated |
| TC-FR-01.7c | Boundary | A blank name; a 101-character name | 400 naming `displayName`; the page refuses a blank name without a request | `ProfileControllerTest`, `ProfilePage.test.tsx` | Automated |
| TC-FR-01.7d | State transition | Change the password from one of two sessions | 200 with a new token; both old tokens get 401 and the new one works; the old password fails and the new one signs in; one `PASSWORD_CHANGED` entry; neither password in the logs; the page carries on with the new token | `ProfileControllerTest`, `ProfilePage.test.tsx` | Automated |
| TC-FR-01.7e | Negative | A wrong or blank current password; a new password too short or unchanged; an account with no password | 400 naming the field, and nothing changes; 409 for the account without a password; the page shows the error under its field and checks the length before sending | `ProfileControllerTest`, `ProfilePage.test.tsx` | Automated |
| TC-FR-01.7f | Security | Five wrong guesses, then the right password; a personal access token | 429, and sign-in shares the limit; the token reads the profile but gets 403 on both changes; every role reaches all three endpoints | `ProfileControllerTest`, `SecurityMatrixTest` | Automated |
| TC-FR-01.7g | Concurrency | The password changes between a sign-in's password check and its token | 401: no token is issued for a version the checked password didn't belong to | `LoginPasswordRaceTest` | Automated |
| TC-FR-01.7h | Concurrency | Another request gets 401 for the old token while this tab changes the password | The tab stays signed in and carries on with the new token | `ProfilePage.test.tsx` | Automated |

### Personal access tokens (FR-23, D38): decision table and boundary values

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-23.1a | Equivalence | Create a token named "Cursor" | 201 with the token (`pat_…`) once; only its SHA-256 hash is stored | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.1b | Equivalence | Access tokens page: create a token, then close the dialog | The token is gone from the page; revoking sends nothing until it is confirmed | `AccessTokensPage.test.tsx` | Automated |
| TC-FR-23.1c | Decision table | Create duplicate active token name (same org) vs revoked name vs different org | Duplicate active is 409; revoked name can be reused (201); separate orgs can use same name | `PersonalAccessTokenTest`, `PersonalAccessTokenRaceTest` | Automated |
| TC-FR-23.1d | Concurrency | Two requests to create the same token name at the same moment | One succeeds (201), one gets 409 Conflict | `PersonalAccessTokenRaceTest` | Automated |
| TC-FR-23.2a | Equivalence | The token calls `GET /api/incidents` | 200, as its owner | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.2b | Decision table | A Viewer's token calls an Engineer action | 403 | `SecurityMatrixTest` | Automated |
| TC-FR-23.2c | State transition | Revoke the token, or disable its owner, then use it | 401 | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.2d | Boundary value | Use the token one second before, and exactly at, 90 days after creation (controlled `Clock`) | 200, then 401 | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.2e | Boundary value | The 60th and the 61st request in one minute | 200, then 429 with `Retry-After` | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.2f | Negative | Send unknown token (`Bearer pat_` followed by 64 zeros) | 401 with WWW-Authenticate header, no authentication context established | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.2g | Security | Downstream authentication context for validated PAT | Synthetic Jwt contains `pat-<id>` instead of raw token secret, retaining user claims and roles | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.3a | Negative | A token calls `POST /api/me/tokens` or `GET /api/me/tokens` | Refused; nothing is created | `PersonalAccessTokenTest` | Automated |
| TC-FR-23.4a | Negative | Create and revoke a token, then read the captured logs | Two audit entries; the token is in no log line | `PersonalAccessTokenTest` | Automated |

### Deploy tracking (FR-20.1): boundary values on the 2-hour window

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-20.1a | Equivalence (invalid) | A deploy for an unknown service | 400 naming the service | `DeployWebhookTest` | Automated |
| TC-FR-20.1b | Equivalence | The same service, version, and time posted twice | Stored once | `DeployWebhookTest` | Automated |
| TC-FR-20.1c | Boundary value | Deploys 2 hours and 1 second, exactly 2 hours, and 1 second before the incident | The last two show with the incident; the first does not | `DeployWebhookTest` | Automated |
| TC-FR-20.1d | Equivalence | Link a deploy to an incident | One timeline entry | `DeployWebhookTest` | Automated |
| TC-FR-20.1e | Equivalence | A deploy linked to the incident that is also in its 2-hour window | Listed once | `DeployWebhookTest.incidentDeployWindow_linkedDeployInsideTheWindowIsListedOnce` | Automated |

### Runbooks (FR-25)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-25.1a | Equivalence | A runbook with three steps | Read back in the same order | `RunbookControllerTest` | Automated |
| TC-FR-25.1b | Equivalence (invalid) | An empty title, or no steps | 400 with a field error | `RunbookControllerTest` | Automated |
| TC-FR-25.1c | Decision table | A Viewer creates, edits, or deletes a runbook | 403 | `SecurityMatrixTest` | Automated |
| TC-FR-25.1d | Equivalence | Create, edit, and delete a runbook | One audit entry each | `RunbookControllerTest` | Automated |
| TC-FR-25.2a | Equivalence | Open an incident whose service has runbooks, as an Engineer and as a Viewer | Both see the runbooks; only the Engineer sees editing | `IncidentDetailPage.test.tsx` (suggested runbooks and ordered steps); `RunbooksPage.test.tsx` (Viewer/Engineer permissions) | Automated (Bhakti) |

### Logs and metrics through the backend (FR-26, FR-27, D34)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-26.1a | Equivalence | Each combination of service, level, text, and time range, against a stubbed Loki | The query is built from those parameters only; text from the user never becomes query syntax | `TelemetryServiceTest` | Automated |
| TC-FR-26.1b | Equivalence | Logs page: set the filters, then click a field in a JSON line | The request carries the service, level, text, and time range; the clicked field keeps only the loaded lines with that value, and sends nothing new | `LogsPage.test.tsx` | Automated |
| TC-FR-26.1d | Concurrency | Logs page: a level is set while the typed text still waits its 400 ms | Both the text and the level end up in the URL | `LogsPage.test.tsx` | Automated |
| TC-FR-26.1e | Boundary value | Logs page: "Last 15 minutes", asked again an hour later | The second request asks from 15 minutes before it, so the window never grows past the range | `LogsPage.test.tsx` | Automated |
| TC-FR-26.1c | Negative | Run a query, then read the captured logs | The read token is in no log line | `TelemetryServiceTest` | Automated |
| TC-FR-26.2a | Boundary value | A time range of exactly 24 hours, and of 24 hours and 1 second | Accepted; 400 | `TelemetryServiceTest` | Automated |
| TC-FR-26.3a | Negative | The stubbed Grafana never answers | 503 within the timeout; other endpoints still answer | `TelemetryServiceTest` | Automated |
| TC-FR-26.1f | Equivalence | The org sets a log service label (`service_name`), then clears it | Logs are asked for by `{service_name="…"}` while metrics keep the service label; cleared, logs use the service label again; a label that is not a Prometheus name is refused | `TelemetryConnectionTest.logsCanUseTheirOwnServiceLabelAndFallBackToTheMetricsOne`, `IntegrationsPage.test.tsx` | Automated |
| TC-FR-26.1g | Negative | The Integrations page against a backend from before the log label | It still opens, with the log label empty | `IntegrationsPage.test.tsx` | Automated |
| TC-FR-26.3b | Negative | The saved Loki address is refused now (its check fails, or its host is gone) while Prometheus is fine | Metrics still answer; logs give 503 naming the Loki address; Test reports `ok` for metrics and the Loki problem for logs | `TelemetryConnectionTest.aLokiAddressRefusedNowStillLeavesMetricsWorking` | Automated |
| TC-FR-27.1a | Equivalence | Each metric (`requestRate`, `errorRate`, `latencyP50`, `latencyP95`) against a stubbed Prometheus | The query built for it; the series returned | `TelemetryServiceTest` | Automated |
| TC-FR-27.1b | Equivalence | A service with traffic and no 5xx | Error rate is 0%, not "no traffic" (`or vector(0)`); with no traffic at all it is still empty | `TelemetryServiceTest` | Automated |
| TC-FR-27.1c | Equivalence | Charts for a quiet service: 0.017 req/s at peak, and latency under 10 ms | The scale reads 0, the middle and a rounded top (0.6 and 1.2 req/min); the times across the window in IST; latency in tenths of a millisecond | `MetricsPage.test.tsx`, `formatMetric.test.ts` | Automated |
| TC-FR-27.1d | Equivalence | Demo-shop requests of a few milliseconds | They land in a duration bucket at or under 100 ms, so p50 and p95 read the real latency (the edges are in seconds) | `test_telemetry.py::test_request_duration_buckets_are_in_seconds` | Automated |
| TC-FR-27.1e | Security | Search the demo shop for an email address | Its log line carries the query's length, never its text, since logs leave the shop for Grafana | `test_telemetry.py::test_search_logs_count_the_query_but_never_send_its_text` | Automated |
| TC-FR-27.1f | Negative | The log exporter can't be built | The request still succeeds and logs stay on stdout; one warning, no retry per line | `test_telemetry.py::test_a_log_exporter_that_cannot_be_built_leaves_the_shop_logging_locally` | Automated |
| TC-FR-27.2a | Equivalence | Incident page with no deploys, logs, or evidence | Each section shows its empty state; a Viewer sees no Link or add actions | `IncidentEvidence.test.tsx` | Automated |
| TC-FR-27.2b | Negative | Incident page while logs and metrics answer 503 (not connected) | Each affected section shows its own server reason, and Add evidence stays enabled | `IncidentEvidence.test.tsx` (Grafana unavailable) | Automated |
| TC-FR-27.2c | Boundary value | Read logs and metrics on an incident detail page | All requests use the incident's service, start one hour before it opened, and cover at most 24 hours. The four metric kinds are requested | `IncidentEvidence.test.tsx` (reads logs and metrics for the hour before the incident onward, at most 24 hours) | Automated |
| TC-FR-27.3a | Negative | Metrics page while the API answers 503 | A clear message; the rest of the page works | `MetricsPage.test.tsx` | Automated (Himanshu) |
| TC-FR-27.3b | Equivalence (invalid) | Metrics page opened with `?serviceId=999&timeRange=2d`, or with `?from=abc&to=xyz` | The first service and the last hour; `from` and `to` are ignored and the page still renders | `MetricsPage.test.tsx` (URL values that are not options) | Automated |
| TC-FR-27.3c | Equivalence | Refresh clicked once on the Metrics page | Each of the four metrics is requested once more, not twice | `MetricsPage.test.tsx` (refresh) | Automated |

### Each org's own Grafana (D49, #260)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-D49a | Org isolation | Two orgs, each with a service named Payments and its own Grafana, read logs and metrics | Each org's requests reach only its own Grafana, with its own token | `TelemetryConnectionTest.eachOrgReadsLogsAndMetricsOnlyFromItsOwnGrafana` (Testcontainers) | Automated |
| TC-D49b | Negative | An org with no connection reads logs | 503 "Telemetry isn't connected for your organization"; no Grafana is called | `TelemetryConnectionTest.withoutItsOwnConnectionAnOrgGets503AndNeverAnotherOrgsData`, `TelemetryServiceTest` | Automated |
| TC-D49c | Negative | Save a connection, then read it, the database row, and the audit log | The token is never returned, stored in the clear, or audited; a ciphertext moved to another org does not decrypt | `TelemetryConnectionTest.theTokenIsNeverReturnedStoredInTheClearOrAudited`, `TokenCipherTest` | Automated |
| TC-D49d | Equivalence (invalid) | A URL that is http, has no host, has user info, or points at loopback, private, link-local, or another internal address | 400 on that field | `TelemetryHttpTest` | Automated |
| TC-D49e | Negative | A name that passed the check resolves to our own machine when the call is made | Refused while connecting; the request never leaves | `TelemetryHttpTest.theConnectionItselfRefusesAnInternalAddressEvenIfTheCheckWasSkipped` | Automated |
| TC-D49f | Equivalence | The org names its label, counter, and status label; a service sets its own label value | The queries use those names and that value | `TelemetryConnectionTest.aServiceCanSayHowItIsLabelledAndTheOrgItsMetricNames` | Automated |
| TC-D49g | Equivalence | Grafana's own webhook body with a firing and a resolved alert, then the same firing alert again | One incident; the resolved alert is listed as skipped; the repeat is counted once | `GrafanaWebhookTest` | Automated |
| TC-D49h | Equivalence | Integrations page: connect, save again, test, disconnect | The first save needs a token; the saved token is never shown and an empty field keeps it; bad names and URLs are refused before the request; each store's test result shows; disconnecting asks first | `IntegrationsPage.test.tsx` | Automated |
| TC-D49i | Concurrency | Save twice using the same loaded Grafana settings version | First update returns an incremented version; second returns 409 and leaves the first settings intact | `TelemetryConnectionTest.aSecondSaveWithTheSameVersionCannotOverwriteTheFirst` | Passed (2026-12-03, 06c8b95) |
| TC-D49j | Negative | Save an existing Grafana connection without `expectedVersion` | 400 on `expectedVersion`; saved connection stays intact | `TelemetryConnectionTest.changingAnExistingConnectionRequiresTheLoadedVersion` | Passed (2026-12-03, 06c8b95) |
| TC-D49k | Concurrency | First connect, then edit with a loaded version and receive a 409 | First connect omits `expectedVersion`; edits send the loaded version including zero; the conflict shows the server message and reloads the winning settings | `IntegrationsPage.test.tsx` | Passed (2026-12-03, 06c8b95) |

### Google and GitHub sign-in (D50)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-D50a | Equivalence | A verified Google account with no Settle account signs in, then names an org | A sign-up code; its details show the email; finishing creates the person with no password, the provider link, and an Admin membership; the code works once | `OAuthSignInServiceTest.aNewVerifiedAccountNamesItsOrgThenSignsUpWithNoPassword` (Testcontainers) | Automated |
| TC-D50b | Equivalence | A linked account signs in again | A login code that becomes a token once; a second exchange gets 401 | `OAuthSignInServiceTest.aLinkedAccountSignsInWithACodeThatWorksOnce` | Automated |
| TC-D50c | State transition | A verified GitHub account whose email matches a password account | Linked; the password is dropped; the old session token and a personal access token made before get 401; `ACCOUNT_LINKED` is audited; the code signs in to the same org | `OAuthSignInServiceTest.theFirstSignInLinksTheAccountWithThatEmailDropsItsPasswordAndEndsItsSessionsAndAccessTokens` | Automated |
| TC-D50d | Negative | An unverified email, and no email at all | Sent to `/login?oauth=unverified`; no code and no person created | `OAuthSignInServiceTest.anUnverifiedOrMissingEmailIsRefusedAndCreatesNothing` | Automated |
| TC-D50e | Negative | A disabled member signs in with Google | Sent to `/login?oauth=disabled`; nothing is linked and the password stays | `OAuthSignInServiceTest.aDisabledMemberIsRefusedAndTheirAccountIsLeftAsItWas` | Automated |
| TC-D50f | Negative | A sign-up code exchanged as a login code, a login code read as a sign-up code, an expired code, a made-up code | 401 each time | `OAuthSignInServiceTest.aCodeOfTheWrongKindOrPastItsLifetimeIsRefused` | Automated |
| TC-D50g | Equivalence | Start Google and GitHub sign-in, with a forged Host header; a provider that isn't set up; a callback with no sign-in behind it | 302 to the provider with the registered callback on `APP_PUBLIC_URL` and the right scopes; 404; back to `/login?oauth=failed` | `OAuthControllerTest` | Automated |
| TC-D50h | Equivalence | Sign-up details, sign-up, then a login code, over HTTP | 200 with the email; 201 with the new org and an Admin token; 200, then 401 for the reused code | `OAuthControllerTest.aSignUpCodeShowsItsDetailsThenCreatesTheOrgAndALoginCodeWorksOnce` | Automated |
| TC-D50l | Negative | Redeem a login code while the browser still sends a revoked or expired bearer token | 200: the code endpoints ignore the old token | `OAuthControllerTest.aCodeIsRedeemedEvenWhenTheBrowserStillSendsAnOldToken` | Automated |
| TC-D50m | Equivalence | Load a GitHub user from a server that answers like api.github.com; another provider; a primary email GitHub hasn't verified | The primary verified email is added from `/user/emails` with the user's token; no email lookup for another provider; none added when unverified | `ProviderUserServiceTest` | Automated |
| TC-D50i | Equivalence | Sign-in and sign-up pages with two, then no, providers set up; a return with `?oauth=unverified` | A button per provider linking to its sign-in; none when the server has none; the reason shown | `OAuth.test.tsx` | Automated |
| TC-D50j | Concurrency | The callback page with a code, rendered under React's StrictMode | The code is sent once, leaves the address bar, and the person lands on Home; a used code shows the server's message | `OAuth.test.tsx` | Automated |
| TC-D50k | Equivalence | The finish-sign-up page with a code, then with an expired one | The provider's email shown and the name filled in; it sends the org name and lands on Home; an expired code shows a way back | `OAuth.test.tsx` | Automated |

### Evidence links (FR-09.3)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-09.3a | Equivalence (invalid) | A `javascript:` link, and an `ftp:` link | 400 | `IncidentControllerTest.invalidEvidenceUrlReturns400` (Testcontainers) | Automated |
| TC-FR-09.3b | Concurrency | Two people add evidence to one incident at once | Both are saved; no version conflict | `EvidenceConcurrencyTest.twoConcurrentEvidenceLinksAreSavedWithoutChangingVersion` (Testcontainers) | Automated |
| TC-FR-09.3c | Equivalence | Add evidence to a CLOSED incident | Accepted; the incident stays CLOSED | `IncidentControllerTest.evidenceAllowedOnClosedIncident` (Testcontainers) | Automated |
| TC-FR-09.3d | Equivalence (invalid) | Incident page: a `javascript:` link, then an https link | The first is refused before anything is sent; the second is sent and listed as a link that opens in a new tab | `IncidentEvidence.test.tsx` | Automated |

### History search (FR-17)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-17.1a | Equivalence | A word found only in a title, only in a description, and only in a timeline entry | Each incident is found, with where it matched | `IncidentSearchTest` | Automated |
| TC-FR-17.1b | Decision table | A query with each filter (service, severity, status) | Only incidents matching the query and the filter | `IncidentSearchTest` | Automated |
| TC-FR-17.1c | Boundary value | 20 and 21 matches | One page, then two pages | `IncidentSearchTest` | Automated |
| TC-FR-17.1d | Equivalence | A word that matches nothing | 200 with no results | `IncidentSearchTest` | Automated |
| TC-FR-17.1e | Equivalence | Search page: set the filters, then reload | The filters stay in the URL; an empty result shows the empty state | `HistorySearchPage.test.tsx` | Automated |
| TC-FR-17.1f | Concurrency | A filter is set while the typed keyword still waits its 400 ms | Both the keyword and the filter end up in the URL | `HistorySearchPage.test.tsx` | Automated |
| TC-FR-17.1g | Equivalence | Search by meaning with service, severity, status, and page filters | Returns ranked results with the same filters and pagination | `IncidentSimilarityTest.semanticSearchAppliesFiltersAndPagination` (Testcontainers with pgvector) | Automated |
| TC-FR-17.1h | Equivalence | Semantic mode with a blank query and active filters | Returns the filtered keyword results without an AI request | `IncidentSimilarityTest.blankSemanticQueryFallsBackToFilteredKeywordSearch` | Automated |

### AI-1 Find similar (FR-18, D44)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-D44a | Equivalence | Store and read back a 768-dimension vector in the `incident` schema | 768 dimensions and the same values | `DatabaseSchemaTest.pgvectorExtensionStoresAndReads768DimensionVectorsInIncidentSchema` | Automated |
| TC-D44b | Equivalence | A new incident, then the background worker receives a valid embedding from `POST /embed` | Creation does not call the AI service; the worker stores the 768-value embedding on the incident | `IncidentEmbeddingTest.creationQueuesEmbeddingForBackgroundWorker`, `IncidentEmbeddingTest.retryStoresPreviouslyUnavailableEmbedding` (Testcontainers) | Automated |
| TC-FR-18.1a | Equivalence | Older and newer incidents include four above-threshold candidates and one below-threshold candidate | Only incidents created before the source are returned; the top 3 above-threshold incidents are returned in score order | `IncidentSimilarityTest.similarIncidentsAreThresholdedOrderedAndCapped` (Testcontainers with pgvector) | Automated |
| TC-FR-18.1b | Equivalence | Similarity query on a title with open and resolved candidates | The closest open candidate is a warning; no incident is merged or created | `IncidentSimilarityTest.duplicateCheckReturnsOnlyOpenMatches` (Testcontainers with pgvector) | Automated |
| TC-FR-18.1c | Org isolation | An equally similar incident exists in another organization | Neither similar-incidents nor duplicate-check returns the other org's incident | `OrgIsolationTest.similarSearchNeverReturnsAnEquallySimilarIncidentFromAnotherOrg`, `OrgIsolationTest.duplicateCheckDoesNotReturnAMoreSimilarIncidentFromAnotherOrg` | Automated |
| TC-FR-18.2a | Equivalence | Incident page and declare form | Similar incidents are labelled as AI; the duplicate warning never blocks declaring; with AI off nothing shows | `SimilarIncidents.test.tsx` | Automated |
| TC-FR-18.2b | Negative | The AI returns hypotheses with no references, empty references, or a reference to evidence it was not given | Only hypotheses whose every reference is real evidence are stored, ranked in order with confidence kept within 0 to 1 | `InvestigationServiceTest.investigateKeepsOnlyHypothesesWithRealEvidenceAndFillsBlankModelOutput` | Automated |
| TC-FR-18.4a | Negative | The AI service is down, slow, or `AI_SERVICE_URL` is unset during incident creation | The incident is created; failed embeddings remain retryable and the client respects its timeout | `AiEmbeddingClientTest`, `IncidentEmbeddingTest` (Testcontainers) | Automated |
| TC-FR-18.4b | Negative | The AI service is unavailable or unset for AI-1 lookups | Similar results are `[]`; duplicate check is false/null; semantic search is empty, all with 200 | `IncidentSimilarityTest.aiOffReturnsEmptySimilarSearchAndDuplicateResults` | Automated |
| TC-FR-18.4c | Transaction boundary | Duplicate-check and semantic-search requests embed a query before database access | The AI embedding request runs without an open database transaction | `IncidentSimilarityTransactionTest` | Automated |

### AI-2 AI SRE in the app with Accept and Reject (Issue #242, FR-18, FR-19)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-18.1d | Equivalence | An Engineer/Admin investigates an incident with telemetry, timeline, and deploys | Result is stored with hypotheses and evidence attribution and returned; get latest returns it | `InvestigationIntegrationTest.investigateStoresVerifiedResultAndGetLatestReturnsIt` | Automated |
| TC-FR-18.4d | Negative | The AI service is down or slow (503) | 503 returned, incident unaffected and still loads cleanly | `InvestigationIntegrationTest.aiDownReturns503AndIncidentStillLoadsUnaffected`, `AiInvestigationClientTest` | Automated |
| TC-FR-18.4e | Transaction boundary | Investigation gathers evidence, calls AI service, and stores result | The AI investigation call runs outside database transaction | `InvestigationTransactionTest.investigationCallsAiOutsideDatabaseTransaction` | Automated |
| TC-FR-19.1a | Role-based access | Viewer attempts to trigger investigation or decide on an action | Refused with 403 Forbidden | `InvestigationIntegrationTest.viewerCannotInvestigateOrDecide`, `SecurityMatrixTest` | Automated |
| TC-FR-19.2a | Equivalence | An Engineer/Admin accepts or rejects an action | Decision is recorded with actor and timestamp; timeline entry is appended | `InvestigationIntegrationTest.acceptAndRejectActionsAreAttributedOnTimelineAndExecuteNothing` | Automated |
| TC-FR-19.2b | Concurrency / conflict | An action that has already been decided is decided again | Refused with 409 Conflict | `InvestigationIntegrationTest.decideAlreadyDecidedActionReturnsConflict` | Automated |
| TC-FR-19.3a | Negative | An action is accepted or rejected | Nothing is executed; incident status remains unchanged | `InvestigationIntegrationTest.acceptAndRejectActionsAreAttributedOnTimelineAndExecuteNothing` | Automated |

### AI-3 drafting (Issue #246, FR-11.4)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-11.4a | Equivalence | Request SUMMARY, STATUS_UPDATE, and POSTMORTEM drafts | Each returns kind, text, generatedAt, and the six postmortem fields only for POSTMORTEM; drafting saves no timeline entries | `DraftIntegrationTest.eachDraftKindReturnsItsExpectedShapeWithoutSavingAnything`, `test_drafting.py` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4b | Negative | AI output invents an INC- reference or timeline entry reference | Fabricated references are removed from text and structured postmortem fields; real references remain | `DraftIntegrationTest.inventedIncidentAndEntryReferencesAreRemoved`, `test_drafting.py::test_draft_drops_invented_references` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4c | Negative | AI is unset, down, or slow | Existing incident gets 503 and remains usable; incident lookup runs first, so missing or other-org incidents get 404 | `DraftTransactionTest.disabledAiReturns503OnlyAfterIncidentLookup`, `DraftIntegrationTest.aiDownReturns503AndIncidentStillWorks`, `AiDraftClientTest`, `OrgIsolationTest` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4d | Role-based access | Viewer requests a draft | 403 Forbidden; Engineer/Admin requests follow the incident lookup and AI availability rules | `DraftIntegrationTest.viewerGets403`, `SecurityMatrixTest` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4e | Transaction boundary | A draft loads its evidence and calls AI | Evidence is copied into plain records in a short transaction; the AI call runs outside a transaction | `DraftTransactionTest.draftingCallsAiOutsideDatabaseTransaction` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4f | Prompt contract | Any draft kind includes AI hypotheses | Prompt marks hypotheses unconfirmed; a suspected cause is never a confirmed root cause unless the timeline confirms it | `test_drafting.py::test_prompt_marks_hypotheses_unconfirmed` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4g | Evidence contract | Incident has follow-ups and an investigation with accepted, rejected, and pending actions | Real follow-ups include title, kind, owner display name, due date, status; latest hypotheses retain rank/title/confidence; accepted AI suggestions are sent separately and are not treated as executed | `DraftIntegrationTest.sendsRealFollowUpsAndLatestHypothesesSeparatelyFromAcceptedActions`, `test_drafting.py::test_prompt_keeps_follow_ups_separate_from_accepted_ai_suggestions` | Passed (2026-11-20, 6f16ece) |
| TC-FR-11.4h | Negative | The model's postmortem output is not JSON, or every section is empty | `postmortem` is null from ai-service and from `POST /api/incidents/{id}/drafts`, never six empty sections; the text stays | `DraftIntegrationTest.aPostmortemWithNoSectionsComesBackAsNone`, `test_drafting.py::test_draft_postmortem_without_any_section_returns_no_postmortem` | Automated |

### AI-4 Triage hint on declare form (Issue #247)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-AI-4a | Equivalence | Stubbed `/triage` with valid title, similar incidents, and org services | 200 with `aiGenerated: true`, suggested severity, valid org service, and human-readable reason | `TriageHintServiceTest`, `test_triage.py` | Automated |
| TC-AI-4b | Scenario | Click Apply button on displayed AI triage hint | Form's severity and service fields are populated with the suggested values | `TriageHint.test.tsx` | Automated |
| TC-AI-4c | Scenario | AI triage hint displayed without clicking Apply | Form values remain untouched/unchanged; user retains full manual control | `TriageHint.test.tsx` | Automated |
| TC-AI-4d | Negative | AI service returns 503, times out, or is offline | Triage hint is silently hidden and incident declaration proceeds normally without blocking | `TriageHint.test.tsx`, `IncidentControllerTest` | Automated |
| TC-AI-4e | Decision table | A title or description with a SEV1 or SEV2 phrase and a minor-issue phrase ("Total outage ... UI issue", "Data loss ... low priority", "Partial outage ... UI issue") | The stronger phrase decides: SEV1, SEV1, SEV2; "slow render" alone still gives SEV4 | `test_triage.py::test_a_strong_impact_phrase_beats_a_minor_issue_phrase` | Automated |

### Public status page (FR-21, D45): decision table on who may publish

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-21.1a | Negative | `GET /api/public/status/{slug}` for an incident with an internal title, a comment, and named people; a second org's services and updates; a service an Admin did not publish | None of them in the response; only the published updates, under the service's public name | `PublicStatusTest` | Automated |
| TC-FR-21.1b | Equivalence | Fixed monitor results today, 10 days ago, and 100 days ago | 90-day uptime from the first two only (75.00%), each day's percentage, and null for a day with no check | `PublicStatusTest` | Automated |
| TC-FR-21.1c | Equivalence | `/status/{slug}` with each health state, an active incident, and a past one | Each service under its public name with its health and 90-day bars; the banner follows the worst service or an open incident; updates newest first | `StatusPage.test.tsx` | Automated |
| TC-FR-21.1d | Negative | `/status/{slug}` for a slug no org uses, and `/status` alone | "Status page not found"; the bare address says how to find a page; the page is read with no token | `StatusPage.test.tsx` | Automated |
| TC-FR-21.1e | Equivalence | An Admin ticks "Show this service on the status page" with no public name, then adds one | Refused with the server's message and nothing sent; then sent with the public name | `ServicesPage.test.tsx` | Automated |
| TC-FR-21.1o | Equivalence | The team resolves an incident without posting a public RESOLVED update; once 1 hour ago with its last public note 3 hours ago, once yesterday with its last note 100 days ago | Listed as resolved at the time the team resolved it (1 hour ago), not at its last note; the one resolved yesterday is listed though its notes are older than 90 days | `PublicStatusTest` | Automated |
| TC-FR-21.2b | Decision table | The incident page for a Viewer, another Engineer, the Lead, the Comms, and an Admin | No section for the Viewer; a note and the status page link for the other Engineer; the form for the rest, which posts the update; a 409 shows the server's reason | `IncidentsPage.test.tsx` | Automated |
| TC-FR-21.2a | Decision table | The incident's Lead, its Comms, an Admin, another Engineer, and a Viewer post a public update | Accepted for the first three, with a timeline entry naming each; 403 for the other two | `PublicStatusTest`, `SecurityMatrixTest` | Automated |

### Status-pages management screen (FR-21.1, Issue #164)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-21.1f | Scenario | Open `/status-pages`, copy the org's public URL, and choose Open | URL uses the current origin and org slug; clipboard contains it; Open uses a new tab; posting hint links to incidents | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1g | Equivalence | Public API returns a degraded service and an active incident with two updates | Shared health summary, shown-service count, public status badge, newest update only, and its IST time | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1h | State | Admin switches a hidden service on and a published service off | Status-page PATCH sends only visibility, public name and loaded version, then refetches services and public status | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1i | Decision table | Engineer and Viewer open the screen | Public name and Shown/Hidden state are read only; no toggles, editing inputs or Save buttons | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1j | Equivalence | No org services, or services exist but all are hidden | "No services yet" with catalog link, or "Your status page lists no services" with a hint; an empty public page is not called operational | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1k | Negative | Public API fails, or catalog fails then retries | Public error does not hide service controls; catalog can retry without losing the public summary | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1l | State | Admin edits or clears a public name inline | Versioned PATCH saves the name; blank falls back to the service name; unrelated service fields are not sent | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1m | Negative | Clipboard access denied or service update denied | Action error is shown; failed visibility change keeps the saved state and controls remain usable | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-FR-21.1n | Boundary | Screen at 1440 px and 375 px, light and dark; synthetic API data including long names and updates | No page-level horizontal overflow; controls and public URL fit; screenshots remain outside version control | Edge browser check | Passed (2026-11-21, 489fcd3) |

### MCP server (FR-28, D38)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-28.1a | Equivalence | Each read tool against a stubbed REST API | The caller's token is forwarded; the result is shaped for the assistant | `test_mcp_server.py` | Automated |
| TC-FR-28.1b | Negative | The API answers 401, 403, 429, or any other error status | A readable tool error, never data; a 429 says when to try again | `test_mcp_server.py` | Automated |
| TC-FR-28.2a | Negative | List the server's tools | The only write tools are `add_comment` and `acknowledge`. No general status-change, declare or close tool | `test_mcp_server.py` | Automated |
| TC-FR-28.2b | Equivalence | Call `add_comment` and `acknowledge` | Both write tools forward the caller's PAT to backend REST endpoints | `test_mcp_server.py` | Automated |
| TC-FR-28.2c | Negative | Viewer PAT calls `add_comment` or `acknowledge` | Viewer role is refused with a readable HTTP 403 error | `test_mcp_server.py`, `McpAttributionTest` | Automated |
| TC-FR-28.2d | Negative | Call `acknowledge` with a stale expected version | Returns a readable HTTP 409 conflict error with retry guidance | `test_mcp_server.py`, `McpAttributionTest` | Automated |
| TC-FR-28.2e | Equivalence | Add comment using a PAT | Timeline entry and audit log record "(via MCP)" attribution | `McpAttributionTest` | Automated |
| TC-FR-28.2f | Equivalence | Acknowledge incident using a PAT | Timeline entry and audit log record "via MCP" attribution | `McpAttributionTest` | Automated |
| TC-FR-28.2g | Negative | Add comment or acknowledge incident using regular browser JWT | Timeline entry and audit log do NOT contain MCP attribution | `McpAttributionTest` | Automated |
| TC-FR-28.2h | Negative | Call `add_comment` or `acknowledge` with a browser session token instead of a PAT | A readable tool error, and no request reaches the backend | `test_mcp_server.py` | Automated |

### Pages: audit log, service map, SLA clocks

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-US-17a | Equivalence | Audit log page: set the filters and go to page 2 | The request carries the filters and the page | `AuditLogPage.test.tsx` | Automated |
| TC-US-17b | Equivalence | Audit log page | Times in IST; no edit or delete controls | `AuditLogPage.test.tsx` | Automated |
| TC-US-26a | Equivalence | Choose Blast radius, then a service on the map | Everything that depends on it, directly or not, is highlighted and named | `ServiceMapPage.test.tsx` | Automated |
| TC-US-26b | Decision table | A Viewer opens the map and a service form | No dependency editing | `ServiceMapPage.test.tsx`, `ServicesPage.test.tsx` | Automated |
| TC-US-26c | Equivalence | Move between Dependencies and Blast radius with the arrow keys, then choose a service with Enter | The view changes and focus stays on the chosen view; the service opens in it | `ServiceMapPage.test.tsx` | Automated |
| TC-US-26d | Equivalence | In Dependencies, choose a service | It lists what it calls and what calls it, with a link to the service | `ServiceMapPage.test.tsx` | Automated |
| TC-US-26e | State transition | Two services that depend on each other (checkout → payments → checkout), and a loop of three | The loop starts in the first column with no empty column before it; the link back runs below every service and arrives from the left, crossing none; links outside a loop still run left to right | `mapLayout.test.ts` | Automated |
| TC-US-26f | Equivalence | Two separate loops on one map | Each link back gets its own lane and track, so the loops never look joined; the map grows to fit | `mapLayout.test.ts` | Automated |
| TC-FR-16.3e | Boundary value | A controlled clock one second before, exactly at, and one second after the target | Time left; not breached at the target; Breached one second after | `SlaClock.test.tsx` | Automated |
| TC-FR-16.3f | Equivalence | Sort the board by severity, then by time left | The order follows each key | `IncidentsPage.test.tsx` (Incident board sorting) | Automated |
| TC-FR-16.3h | Equivalence | Open the board with no sort chosen: two incidents waiting for acknowledgement (one newer) and an acknowledged one whose clock is nearest | Waiting incidents first, the nearest clock first among them, then the acknowledged one; Urgency is selected | `IncidentsPage.test.tsx` (Incident board sorting) | Automated |
| TC-US-08d | Equivalence | Overview: Acknowledge and take Lead on an OPEN incident | The request carries the version the list showed | `HomePage.test.tsx` | Automated |
| TC-US-08e | State | Overview: acknowledge after the incident changed: someone acknowledged it, or an escalation step ran (409) | Says it changed and reads the list again | `HomePage.test.tsx` | Automated |
| TC-US-12a | Equivalence | Incident list: search and a severity filter, then the board, then a reload | The URL keeps both filters and the view; both views show only the matches | `IncidentsPage.test.tsx` (Incident list views and filters) | Automated |
| TC-US-12b | Equivalence (invalid) | Incident list link with a severity, status and scope that do not exist | Falls back to every severity, status and scope | `incidents/filters.test.ts` | Automated |
| TC-US-03a | Equivalence | Declare dialog: choose SEV1, then Payments | Shows SEV1's meaning and Payments' SEV1 targets | `IncidentsPage.test.tsx` (Incident list views and filters) | Automated |

### Audit log API (FR-13, #153)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-13.2a | Equivalence | Admin requests audit log entries | 200 with actor display name, action, item type, item ID, details, and recorded timestamp | `AuditControllerTest.responseContainsAllRequiredFields` | Automated |
| TC-FR-13.2b | Ordering | Read entries with differing timestamps | Ordered newest first (recordedAt DESC) | `AuditControllerTest.adminReadsAuditEntriesNewestFirst` | Automated |
| TC-FR-13.2c | Boundary value | 51 seeded entries on page 0 | Returns exactly 50 entries for page 0 and totalElements 51 | `AuditControllerTest.auditEntriesArePaginatedInPagesOfFifty` | Automated |
| TC-FR-13.2d | State / Boundary | Page traversal across 52 records | Page boundaries do not duplicate or skip records under a stable dataset | `AuditControllerTest.pageBoundariesDoNotDuplicateOrSkipRecords` | Automated |
| TC-FR-13.2e | Equivalence | Filter by itemType | Returns only entries matching the specified item type | `AuditControllerTest.filtersByItemType` | Automated |
| TC-FR-13.2f | Equivalence | Filter by itemId | Returns only entries matching the specified item ID | `AuditControllerTest.filtersByItemId` | Automated |
| TC-FR-13.2g | Equivalence | Filter by actorId | Returns only entries initiated by the specified actor | `AuditControllerTest.filtersByActor` | Automated |
| TC-FR-13.2h | Boundary value | Filter by time range [from, to) | Returns entries within inclusive `from` and exclusive `to` bounds | `AuditControllerTest.filtersByTimeRange` | Automated |
| TC-FR-13.2i | Decision table | Combined itemType and actorId filters | Returns only records matching every supplied filter (AND semantics) | `AuditControllerTest.combinesFiltersUsingAndSemantics` | Automated |
| TC-FR-13.2j | Equivalence | Filter with no matching records | 200 with empty content and totalElements = 0 | `AuditControllerTest.emptyResultsReturnAnEmptyPage` | Automated |
| TC-FR-13.2k | Equivalence (invalid) | Negative page, invalid timestamp, from >= to, unknown itemType | 400 Bad Request with field errors | `AuditControllerTest.invalidPageAndTimeRangeReturn400` | Automated |
| TC-FR-01.2f | Decision table | Engineer calls `GET /api/audit` | 403 Forbidden | `SecurityMatrixTest.endpointSecurityMatrix` | Automated |
| TC-FR-01.2g | Decision table | Viewer calls `GET /api/audit` | 403 Forbidden | `SecurityMatrixTest.endpointSecurityMatrix` | Automated |
| TC-FR-01.2h | Decision table | Unauthenticated call to `GET /api/audit` | 401 Unauthorized | `SecurityMatrixTest.endpointSecurityMatrix` | Automated |
| TC-FR-13.3b | Negative | Repeated reads to `GET /api/audit` | Audit log row count and entry contents remain completely unchanged | `AuditControllerTest.readingAuditLogDoesNotChangeExistingEntries` | Automated |
| TC-FR-13.2l | Equivalence | System-generated audit record with null actor | 200 with null actorDisplayName, entry successfully returned | `AuditControllerTest.systemGeneratedEntryWithNullActorIsHandledCorrectly` | Automated |
| TC-FR-13.2m | Ordering | Entries with identical recordedAt timestamps | Secondary sort by id DESC produces deterministic ordering | `AuditControllerTest.equalTimestampsDeterministicOrdering` | Automated |
| TC-FR-13.3c | Negative | POST, PUT, DELETE requests to `/api/audit` | 405 Method Not Allowed; endpoint is strictly read-only | `AuditControllerTest.mutationMethodsAreNotExposed` | Automated |

## Sprint 5

### Follow-ups API (FR-11.3, #240): boundary values on the due date

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-11.3a | Equivalence | An Engineer adds a CORRECTIVE and an Admin a PREVENTIVE follow-up | 201 with owner, due date, OPEN, not overdue; a timeline entry for each | `FollowUpControllerTest.createsACorrectiveAndAPreventiveFollowUp` | Automated |
| TC-FR-11.3b | Boundary | Due date the day before today (UTC), then today (UTC) while it is already tomorrow in IST | 400 on `dueDate`, then 201 | `FollowUpControllerTest.aDueDateBeforeTodayInUtcIsRefusedAndTodayIsAccepted` | Automated |
| TC-FR-11.3c | Equivalence (invalid) | Owner from another org, or an id that does not exist | 400 on `ownerId`, nothing saved | `FollowUpControllerTest.anOwnerFromAnotherOrgOrNoOneIsRefused`, `OrgIsolationTest` | Automated |
| TC-FR-11.3d | Boundary | Clock at 23:59:59 UTC on the due date, then 00:00 the day after | `overdue` false, then true | `FollowUpControllerTest.overdueIsFalseOnTheDueDateAndTrueTheDayAfter` | Automated |
| TC-FR-11.3e | State | Status to DONE, DONE again, then IN_PROGRESS | `completedAt` set and one timeline entry; nothing more; cleared on reopening | `FollowUpControllerTest.doneSetsCompletedAtAddsATimelineEntryAndIsNeverOverdue` | Automated |
| TC-FR-11.3f | Decision table | A Viewer adds, changes, and reads follow-ups | 403, 403, 200 | `FollowUpControllerTest.aViewerReadsFollowUpsButCannotAddOrChangeThem`, `SecurityMatrixTest` | Automated |
| TC-FR-11.3g | Equivalence | `GET /api/follow-ups` with `owner=me`, a user id, `status`, and `overdue` true and false | Only the matching follow-ups, soonest due first, across incidents; 400 for an unknown owner or status | `FollowUpControllerTest.theOrgListFiltersByOwnerStatusAndOverdue` | Automated |
| TC-FR-11.3h | Concurrency | A rename read the follow-up, then another request marked it DONE before the rename saved | The rename is refused (409 through the API); the follow-up stays DONE | `FollowUpControllerTest.aSaveFromAStaleReadIsRefusedInsteadOfUndoingAnotherSave` | Automated |
| TC-FR-11.3i | Concurrency | On the postmortem page, mark a follow-up DONE after someone else changed its owner or title | The request carries only the status, so their change stays | `PostmortemPage.test.tsx` | Automated |

### Insights API (FR-12.1, #243): aggregate metrics across incidents, follow-ups, and notifications

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-12.1a | Equivalence | GET /api/insights with days=7, 30, and 90 (or omitted default 30) | 200 with from, to half-open window, MTTA/MTTR, breakdowns, SLA breach rates, follow-ups, and outOfHoursPages | `InsightsControllerTest.validDays_returns200WithCompleteStructure`, `defaultDays_defaultsTo30` | Automated |
| TC-FR-12.1b | Boundary | Half-open window: incident created at exactly `from` included; incident created at exactly `to` excluded | `from` included in counts, `to` excluded | `InsightsServiceTest.dateBoundaries_halfOpenIntervalVerified` | Automated |
| TC-FR-12.1c | Equivalence (invalid) | GET /api/insights with days=0, 1, 14, 60, 365, -7, or abc | 400 Bad Request with field error on days | `InsightsControllerTest.invalidDays_returns400` | Automated |
| TC-FR-12.1d | Boundary | SLA exact target matches duration (response or resolution) | Not counted as breach (breach is strictly > target) | `InsightsServiceTest.slaBreachRate_exactTargetIsNotBreach_exceededIsBreach` | Automated |
| TC-FR-12.1e | Equivalence | In-flight incident within target vs overdue | In-flight within target excluded from SLA denominator; in-flight overdue counted as breach | `InsightsServiceTest.slaBreachRate_inFlightEventsExcludedFromDenominator`, `slaBreachRate_overdueInFlightIncidentsCountedAsBreached` | Automated |
| TC-FR-12.1f | Decision table | Roles Admin, Engineer, Viewer, and unauthenticated | Admin, Engineer, Viewer get 200; unauthenticated gets 401 | `InsightsControllerTest.roleAccess_permittedRoles`, `unauthenticated_returns401`, `SecurityMatrixTest.endpointSecurityMatrix` | Automated |
| TC-FR-12.1g | Equivalence | Multi-tenant isolation: requests from Org B cannot see Org A incidents, follow-ups, or notifications | Org B receives empty/zero metrics | `InsightsOrgTest.crossOrganizationDataIsolation` | Automated |
| TC-FR-12.1h | Boundary | Out-of-hours pages: weekday 09:00 to 18:00 IST working hours vs weekend / off-hours; genuine pages only, excluding reassignments and role assignments | Only off-hours or weekend incident pages count towards outOfHoursPages | `InsightsServiceTest.outOfHoursPages_countsOnlyOutOfHoursNotifications`, `InsightsControllerTest.endToEndAggregations` | Automated |

### Insights page (FR-12.1, #244): range selection, stat tiles, and breakdown bars

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-12.1i | Equivalence | Select 7, 30, or 90-day range on `/insights` | Selected range updates URL search parameter `?days=`, sends matching API request, and preserves unrelated URL parameters | `InsightsPage.test.tsx` (URL and date ranges) | Automated |
| TC-FR-12.1j | Boundary value | Null metrics and empty breakdown lists vs genuine numeric zeros | Null metric, null rate, empty service list, and zero total incidents display "No data yet"; numeric 0 displays as 0 | `InsightsPage.test.tsx` (Missing values handling, Zero values handling), `format.test.ts` | Automated |
| TC-FR-12.1k | Equivalence | Controlled fixture data rendered into dashboard tiles and breakdown bars | MTTA/MTTR formatted in hours and minutes (mean with median and P90), SLA breach percentages, follow-up metrics, out-of-hours pages, severity proportional bars, and service breakdown rows linking to `/services/{serviceId}` | `InsightsPage.test.tsx` (Successful response rendering) | Automated |

### Live updates (FR-12.3, NFR-14, D46, #241)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-FR-12.3a | Transaction and org isolation | Commit an incident change in one org while both orgs are subscribed; then roll back another change | Only the matching org receives the committed incident ID; rollback sends nothing; HTTP streams use the authenticated org | `LiveUpdatesTest.committedChangeReachesSubscriberOfSameOrgAndNeverAnotherOrg`, `LiveUpdatesTest.rolledBackChangeSendsNothing`, `OrgIsolationTest.eventStreamsUseTheAuthenticatedOrganization` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3b | Equivalence | An `incident-changed` event arrives while the incident detail and incident list are cached | The incident and list refetch without manual reload; the event request sends its token in the Authorization header | `LiveUpdates.test.tsx` (event refetches incident and list) | Passed (2026-11-20, 0e73cb8) |
| TC-NFR-14.2a | Recovery | A network query fails or the stream and its first retry fail with network/gateway errors, then recover | A genuine outage shows the banner; successful recovery clears it | `LiveUpdates.test.tsx`, `events.test.ts` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3c | Publication coverage | Escalation, follow-up creation, public update, and investigation action decision each append a timeline entry | Each committed change reaches the same-org subscriber exactly once and never another org | `TimelineChangePublicationTest.otherTimelineWritersReachOnlySameOrgSubscribers` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3d | Stream lifecycle | A scheduled heartbeat sends to a healthy and a dead emitter | A ping comment is sent every 25 seconds; failed sends remove and complete the dead emitter | `EventStreamServiceTest.heartbeatSendsPingAndRemovesADeadEmitter` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3e | Resource boundary | Six streams are opened for one org/user while other users/orgs subscribe | The sixth closes the oldest; other users/orgs remain; streams have a finite 30-minute timeout and completed streams are removed | `EventStreamServiceTest.sixthStreamCompletesOldestWithoutEvictingOtherUsersOrOrgs`, `streamTimeoutIsFiniteAndCompletionRemovesRegistration` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3f | Authentication | Stream responds 401, no token is present, or an old token receives a late 401 | Shared unauthorized handling signs out the current session and stops retries; no-token subscriptions stay idle; newer sessions survive late 401s | `events.test.ts`, `LiveUpdates.test.tsx` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3g | Reconnect | A connection opens after a disconnect without an incident event | Backoff resets to 1 second and the incident list refetches once on reconnect | `events.test.ts`, `useLiveUpdates.test.tsx` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3h | Recovery | A dropped stream reconnects on the first retry | The backend-unreachable banner never flashes | `useLiveUpdates.test.tsx` | Passed (2026-11-20, 0e73cb8) |
| TC-FR-12.3i | Security | An open event stream whose person then logs out, changes role, is disabled or leaves the org, or whose personal access token is revoked | The stream ends at the next heartbeat (within 25 seconds); other people's streams stay open | `EventStreamServiceTest`, `LiveUpdatesTest.loggingOutEndsTheOpenStream` | Automated |
| TC-FR-12.3j | Boundary value | A stream opened with a token that expires in 10 minutes | Its timeout is 10 minutes, not 30; at the expiry the heartbeat ends it | `EventStreamServiceTest.streamEndsWhenItsTokenExpires` | Automated |
| TC-NFR-14.2b | Error classification | Incident list/detail query or stream returns 403/500 | Application errors are shown without an unreachable banner; only network failures or confirmed gateway outages qualify | `LiveUpdates.test.tsx`, `events.test.ts` | Passed (2026-11-20, 0e73cb8) |

### Postmortems (FR-11.1, DR-06, D17, #239)

| ID | Technique | Input or condition | Expected | Test | Status | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| TC-FR-11.1a | Equivalence | Save all six fields, reload from PostgreSQL, then edit as another responder | One DRAFT with all fields preserved, the last editor as author, and an incremented postmortem version; incident version unchanged | `PostmortemTest.saveReloadsEveryFieldAndNamesTheLastEditor` | Automated | Shane |
| TC-FR-11.1b | Boundary value | Each of the six fields has 10,000, then 10,001 characters | 10,000 accepted; 10,001 gives 400 on that field and preserves the saved text | `PostmortemTest.everyFieldAcceptsTenThousandAndRejectsTenThousandAndOne` | Automated | Shane |
| TC-FR-11.1c | Concurrency | Save or review with a version superseded by another edit | 409; the saved draft, version, author, and timeline stay unchanged | `PostmortemTest.staleUpdateAndReviewLeaveTheSavedDraftAndTimelineUnchanged` | Automated | Shane |
| TC-FR-11.1d | State transition | The author reviews, another responder reviews, then a responder edits | Author gets 409; independent review records reviewer/time and one attributed timeline entry; editing returns to DRAFT and clears review metadata | `PostmortemTest.onlyAnotherPersonCanReviewAndEditingClearsThatReview` | Automated | Shane |
| TC-FR-11.1e | Negative | GET or review with no postmortem; PUT for a missing incident | 404 | `PostmortemTest.missingPostmortemIsNotFoundOnGetAndReview` | Automated | Shane |
| TC-FR-11.1f | Decision table | Each role and no token calls each postmortem endpoint | All authenticated roles read; Engineer/Admin save and review; Viewer gets 403 on writes; no token gets 401 | `SecurityMatrixTest.endpointSecurityMatrix` | Automated | Shane |
| TC-FR-11.1g | Org isolation | Another org's incident has a saved postmortem | GET, PUT, and review return 404 to the caller from the other org | `OrgIsolationTest.anotherOrgsIdsAreNotFound` | Automated | Shane |
| TC-FR-11.1h | Concurrency | PUT has a version when no postmortem exists, or null when a draft already exists | 409; null means the caller saw no postmortem and cannot overwrite a saved draft | `PostmortemTest.nullVersionMeansCreateAndCannotOverwriteAnExistingDraft` | Automated | Shane |
| TC-FR-11.1i | Idempotency | Review an already REVIEWED postmortem using its current version, then repeat with the old version | Current version returns the existing review unchanged and adds no timeline entry; old version gets 409 | `PostmortemTest.repeatingACurrentReviewKeepsItsOriginalReviewerTimeAndTimeline` | Automated | Shane |
| TC-FR-11.1j | Concurrency | Two first drafts overlap, or two edits overlap after reading the same version | Exactly one wins; the loser gets 409 from the unique incident key or optimistic lock, preserving the winner's text and version | `PostmortemConcurrencyTest.overlappingCreatesAndEditsKeepOnlyTheWinningDraft` (PostgreSQL) | Automated | Shane |
| TC-FR-11.1k | Concurrency | The postmortem is fetched again (the network comes back) while the editor has unsaved typing, and again with none | Unsaved typing stays and the next save sends the version it was based on, so a newer save by someone else gets 409; with no unsaved typing the newer copy is shown | `PostmortemPage.test.tsx` | Automated |
| TC-DR-06a | Decision table | Close a RESOLVED SEV1 or SEV2 incident through `POST /api/incidents/{id}/transitions` with no postmortem, a DRAFT, a REVIEWED one edited back to DRAFT, then after a second review | 409 "A reviewed postmortem is required to close a SEV1 or SEV2 incident" and the incident stays RESOLVED until the postmortem is REVIEWED; then 200 and CLOSED | `PostmortemTest.majorIncidentClosesOnlyWithAReviewedPostmortem` | Automated | Shane |
| TC-DR-06b | Decision table | Close a RESOLVED SEV3 or SEV4 incident through `POST /api/incidents/{id}/transitions` with no postmortem | 200 and CLOSED | `PostmortemTest.minorIncidentClosesWithoutAPostmortem` | Automated | Shane |
| TC-DR-06c | Concurrency | An edit has written a reviewed postmortem back to DRAFT and not committed when a close of the SEV2 incident reads it (PostgreSQL) | The close waits for the edit, then gets 409; the incident stays RESOLVED and the postmortem is DRAFT | `PostmortemConcurrencyTest.aClosureOverlappingAnEditWaitsForItAndThenRefuses` | Automated | Shane |
| TC-DR-06d | State transition | A SEV1 incident is lowered to SEV3, then closed without, then with, a reviewed postmortem | 409 until the postmortem is REVIEWED (judged by the highest severity reached, DR-06.3); then 200 and CLOSED | `PostmortemTest.aDowngradedIncidentStillNeedsAReviewedPostmortemToClose` | Automated | Shane |

### Performance and latency (NFR-01, Issue #250)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-NFR-01.1a | Performance | 10 concurrent VUs query the incident board (`GET /api/incidents`) with 1,000 stored incidents | 95th percentile response time $< 2,000\text{ ms}$; HTTP failure rate $< 1\%$ | `perf/nfr-01-1-incidents.js` | Automated |
| TC-NFR-01.1b | Performance | 10 concurrent VUs query incident detail (`GET /api/incidents/{id}`) with 1,000 stored incidents | 95th percentile response time $< 2,000\text{ ms}$; HTTP failure rate $< 1\%$ | `perf/nfr-01-1-incidents.js` | Automated |
| TC-NFR-01.2a | Performance | Webhook alert intake (`POST /webhooks/alerts`) at a constant arrival rate of 10 alerts/sec for 30s | 95th percentile response time $< 1,000\text{ ms}$; HTTP failure rate $< 1\%$ | `perf/nfr-01-2-alerts.js` | Automated |

### Accessibility pass (Issue #251)

| ID | Technique | Input or condition | Expected | Test | Status | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| TC-A11Y-01a | Automated scan | Axe audit on Home page and App Shell in light and dark themes (JSDOM) | 0 critical or serious violations (`color-contrast` disabled in JSDOM) | `Accessibility.test.tsx` (home and app shell have no serious or critical violations) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-01b | Automated scan | Axe audit on Incidents list page (JSDOM) | 0 critical or serious violations | `Accessibility.test.tsx` (incident list has no serious or critical violations) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-01c | Automated scan | Axe audit on Incident detail page (JSDOM) | 0 critical or serious violations | `Accessibility.test.tsx` (incident detail has no serious or critical violations) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-01d | Automated scan | Axe audit on Services catalog page (JSDOM) | 0 critical or serious violations | `Accessibility.test.tsx` (services has no serious or critical violations) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-01e | Automated scan | Axe audit on Public status page `/status/acme` (JSDOM) | 0 critical or serious violations | `Accessibility.test.tsx` (public status page has no serious or critical violations) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-02a | Keyboard navigation | Tab through every Home control, including waiting and in-progress incidents, then Shift+Tab back | All 27 jsdom stops are visible and focusable in DOM reading order; positive-width focus-visible ring or outline required; outline-none does not count | `Accessibility.test.tsx` (every Home control is visible, focusable, and has a focus indicator in page order) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-02b | Keyboard navigation | Tab to skip link from page top | Skip link becomes visible and receives focus ring | `AppShell.test.tsx` (shows the skip link and a focus ring when reached by keyboard) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-03a | Focus management | Open navigation drawer, Tab through controls, dismiss with Escape | Focus trapped inside drawer; wraps on Tab; restored to trigger button on Escape | `Accessibility.test.tsx` (navigation drawer traps focus on tab and restores focus on Escape) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-03b | Focus management | Open "Change status" modal dialog on incident page, Tab past last control, dismiss with Escape | Focus trapped inside modal; wraps past last control; restored to trigger button on Escape | `Accessibility.test.tsx` (app dialogs (Change status on incident page) trap focus and restore focus on Escape) | Passed (2026-11-20, b68579c) | Manan |
| TC-A11Y-04 | Browser scan | Edge/axe color-contrast audit on 5 main pages in light and dark themes | 0 contrast violations (>= 4.5:1 normal text, >= 3:1 large text) | `evidence/a11y/edge-axe-2026-11-20.json` | Passed (2026-11-20, b68579c) | Manan |

### AI incident panel (#249)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-AI-249a | Equivalence | Engineer opens an incident with investigation results | AI summary, ranked hypotheses, confidence and evidence are displayed | `IncidentAIPanel.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249b | Equivalence | Engineer starts an investigation | Investigation request is sent and results are displayed | `IncidentAIPanel.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249c | Decision table | Engineer accepts or rejects a suggested action | Decision is submitted; investigation results and the incident timeline query are refreshed | `IncidentAIPanel.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249d | Decision table | Viewer opens an incident with investigation results | Viewer can read results but cannot investigate or accept/reject actions | `IncidentAIPanel.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249e | Negative | AI investigation endpoint returns 503 | Panel displays an AI-unavailable message; incident page remains usable | `IncidentAIPanel.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249f | Equivalence | Engineer selects Catch me up | AI summary draft appears in an editable text area | `IncidentAIPanel.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249g | Equivalence | Engineer selects Draft update | Generated text fills the public update form and remains editable; it is not automatically published | `PublicUpdateForm.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249h | Negative | AI draft endpoint returns 503 | Public update form displays an AI-unavailable message and remains usable | `PublicUpdateForm.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249i | Equivalence | Engineer or Admin selects Draft postmortem (AI) | POST sends kind POSTMORTEM; all six form fields fill from postmortem and stay editable; no save occurs until Save draft is clicked; explicit save includes edits and the saved version | `PostmortemPage.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249j | Negative | Postmortem draft endpoint returns 503 | The panel's AI-unavailable message is shown; existing form values remain and manual editing/saving stays available | `PostmortemPage.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249k | Role-based access | Viewer opens the postmortem page | Draft postmortem (AI) is hidden along with save controls; the form stays read-only | `PostmortemPage.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249l | Negative | AI response has a null postmortem | An error is shown and the existing form values are preserved | `PostmortemPage.test.tsx` | Passed (2026-11-20, fc9eb15) |
| TC-AI-249m | Negative | An AI postmortem draft fills two sections and leaves four empty | The two sections fill; the four keep what the editor already had | `PostmortemPage.test.tsx` | Automated |

---

## Cypress incident flow (Issue #57)

One scenario runs against the Compose app with a fresh synthetic organisation. AI investigation is
omitted under the issue's 15 November cutoff exception; the approved postmortem step uses the API.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-E2E-57a | End to end | Create users/service/tool, ingest a SEV2 alert, acknowledge, publish a public update, resolve, review a postmortem, add a follow-up, close, and inspect Insights | The incident completes the legal lifecycle, the public update is visible, and MTTA/MTTR include the incident | `cypress/e2e/incident-flow.cy.ts` | Passed (2026-11-20, 07a877c) |
| TC-E2E-57b | Regression | Add Engineer and Viewer consecutively | Each dialog disappears before the next step; each name is asserted in the members table, not a toast | `cypress/e2e/incident-flow.cy.ts` (setup) | Passed (2026-11-20, 07a877c) |
| TC-E2E-57c | Component integration | Enable the Radix status-page checkbox while creating the service | Clicking its labelled button changes aria-checked to true; the public service/update can be read | `cypress/e2e/incident-flow.cy.ts` (service setup) | Passed (2026-11-20, 07a877c) |
| TC-E2E-57d | Decision table | Viewer opens the OPEN incident, then Engineer opens the same incident | Viewer reads the incident/timeline without acknowledge, status, assignment, or evidence actions; Engineer can acknowledge and take Lead | `cypress/e2e/incident-flow.cy.ts` (active Viewer and Engineer) | Passed (2026-11-20, 07a877c) |
| TC-E2E-57e | Decision table | Engineer posts a comment after CLOSED; Viewer reads the closed incident | Comment is saved and visible; Viewer has no comment form/button and cannot open the declare route | `cypress/e2e/incident-flow.cy.ts` (closed incident) | Passed (2026-11-20, 07a877c) |

---

## Demo warm-up readiness (Issue #253)

These shell regression checks use synthetic HTTP responses from a curl stub, without calling deployed services.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-OPS-253a | Decision table | All required health probes return 200 and traffic returns 200 or 202 | Exit 0; actual HTTP codes are printed; fresh-data banner appears | `scripts/test_demo_warmup.sh` (all-healthy, traffic-202) | Passed (2026-11-20, 55fbb07) |
| TC-OPS-253b | Negative | Backend, AI service, or demo shop returns 503 through its retries | Exit 1, no traffic request, no fresh-data banner | `scripts/test_demo_warmup.sh` (backend-503, ai-service-503, demo-shop-503) | Passed (2026-11-20, 55fbb07) |
| TC-OPS-253c | Negative | Traffic is rejected with 401 or 422 | Exit 1, the failing status is printed, no fresh-data banner | `scripts/test_demo_warmup.sh` (traffic-401, traffic-422) | Passed (2026-11-20, 55fbb07) |
| TC-OPS-253d | Resilience | curl connection fails, or a health probe recovers on retry | Connection failure records HTTP 000 and exits 1; recovered health reaches exit 0 | `scripts/test_demo_warmup.sh` (connection-failed, retry-recovers) | Passed (2026-11-20, 55fbb07) |
| TC-OPS-253e | Configuration | Public shop control URL, default loopback target, or a custom internal port | Payload targets the configured allowed internal origin, independently of the public control URL | `scripts/test_demo_warmup.sh` (public-shop-internal-target, custom-internal-port) | Passed (2026-11-20, 55fbb07) |

## Database backup and restore

`scripts/test_db_backup.sh` builds a database from the real Flyway migrations and the dev seed in a throwaway PostgreSQL + pgvector container, then backs it up with `scripts/db-backup.sh` and restores it with `scripts/db-restore.sh`. It runs in the CI **Database backup checks** job.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-OPS-DBa | Positive | Back up the `incident` schema | A custom-format dump that lists every table, readable only by its owner (Linux); no `.partial` file left | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBb | Negative | Restore without `--confirm`, or with `--confirm` naming another database | Refused before connecting; nothing changes | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBc | Negative | Restore to a host that is not this machine without `--production` | Refused before connecting | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBd | Positive | Restore into an empty database | Every table has the source's row count; vector values and `incident.embedding vector(768)` survive | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBe | State | Restore again over changed data and an extra table | The backup's exact state; the extra table is gone; `public` untouched | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBf | Negative | A truncated backup file | Refused; the database is unchanged | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBg | Resilience | The restore fails after the schema was dropped (pgvector already in another schema) | Failure reported; the drop is rolled back and the old schema and data remain | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBh | Compatibility | A backup made by pg_dump 17 (Supabase) restored into PostgreSQL 16 (local) | Restores with the source's row counts; settings the older server lacks (`transaction_timeout`) are left out | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBi | Negative | Restore while a view in `public` and a `public` column of type `incident.vector` depend on the schema | Refused, naming both; they and the schema are unchanged | `scripts/test_db_backup.sh` | Automated |
| TC-OPS-DBj | Negative | Back up a database whose `incident` schema has no tables | Refused as having no table data; no file is written | `scripts/test_db_backup.sh` | Automated |

---

## After Sprint 6

Fixes and checks from the stabilisation pull requests after the last sprint.

### Service deploy compatibility and org follow-ups (PR #295)

These UI tests use synthetic API responses. Missing service versions model the short window when
Vercel has deployed the frontend before Render deploys the backend; backend version validation is unchanged.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-SERVICE-SKEWa | Compatibility | Old backend lists services without version | Services, Escalation and Status pages render the service rather than failing response validation | `ServicesPage.test.tsx`, `EscalationPage.test.tsx`, `StatusPagesPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-SERVICE-SKEWb | Boundary | Save a service form or publication toggle with no loaded version, zero, or seven | Absent version is omitted; zero and seven are sent unchanged; PATCH contains only publication settings and the optional version | `ServicesPage.test.tsx`, `StatusPagesPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIa | Equivalence | Org-wide follow-ups arrive out of due-date order | Table sorts soonest first and shows title, incident link, kind, avatar/name, due date and status | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIb | Decision table | API marks an unfinished item overdue or an item is done | Only overdue, unfinished work receives the Overdue badge; the server's UTC-based overdue flag is used | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIc | State | Select Mine/Everyone, a status, or Overdue only; open a URL with all filters or an owner id | Correct query parameters are sent, URL restores the controls, and other filters remain when one changes | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UId | Roles | Viewer, Engineer and Admin open the page | Viewer reads without status controls; Engineer/Admin can change status through the existing API | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIe | State | Engineer/Admin changes status, or the update fails | Only status is sent; success refetches the list; failure retains the list and previous status and displays the error | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIf | Equivalence | Empty org or filters match nothing | Distinct empty messages; Clear filters removes the query and reloads the unfiltered list | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIg | Negative | List endpoint fails, then recovers | Error state includes a retry action; retry renders the recovered list | `FollowUpsPage.test.tsx` | Passed (2026-11-21, 968f092) |
| TC-FOLLOW-UIh | Browser | Synthetic follow-ups at 1440 and 375 px, light and dark | Table scrolls within its panel; page has no horizontal overflow; filters and status editing remain usable | Edge browser, synthetic API fixtures; screenshots outside repository | Passed (2026-11-21, 703efa3) |

### Service update conflicts and scoped publication (PR #300, FR-14, FR-21)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-SERVICE-LOCKa | State | Two PUTs, two PATCHes, PUT then PATCH, and PATCH then PUT send the same loaded version | First change increments the returned version; second returns the conflict error shape with 409; first change remains and only one update audit exists; list returns versions | `ServiceControllerTest.staleVersionsCannotOverwriteEitherUpdatePath`, `listReturnsAllServicesInAlphabeticalOrder` | Passed (2026-11-21, 489fcd3) |
| TC-SERVICE-LOCKb | State | PATCH publishes under a trimmed name, then hides with a null name | Only publication settings change; description, owner, criticality, internal name and SLA targets remain; SERVICE_UPDATED audit records the actor and publication changes | `ServiceControllerTest.publicationPatchPreservesOtherFieldsAndAuditsTheChange` | Passed (2026-11-21, 489fcd3) |
| TC-SERVICE-LOCKc | Negative / roles | Missing or negative version, invalid/missing publication fields, unknown service, another org's service, non-Admin or unauthenticated PATCH | 400 with field errors, 404 for missing/foreign service, 403 for Engineer/Viewer, 401 without authentication | `ServiceControllerTest`, `SecurityMatrixTest`, `OrgIsolationTest` | Passed (2026-11-21, 489fcd3) |
| TC-SERVICE-LOCKd | Negative | Hibernate throws ObjectOptimisticLockingFailureException after two database writers race | Existing ApiError response with status 409; no catch-all hides permission errors | `ApiExceptionHandlerTest.objectOptimisticLockingFailureUsesTheConflictErrorShape` | Passed (2026-11-21, 489fcd3) |
| TC-SERVICE-LOCKe | State | Status-page name save conflicts, then user chooses Reload and saves again | PATCH sends only publicVisible, publicName and loaded version; conflict message and Reload are shown; GET refetches the service; retry uses its new version | `StatusPagesPage.test.tsx` | Passed (2026-11-21, 655d788) |
| TC-SERVICE-LOCKf | State | Service form conflicts or its parent receives a background refetch while editing | Typed values and original version stay until explicit Reload; Reload fetches latest values/version; next PUT uses that version | `ServicesPage.test.tsx`, `ServiceFormDialog.test.tsx` | Passed (2026-11-21, 655d788) |

### Frontend product review fixes (1 December 2026)

A product review of the deployed app found places where the screens or the landing page promised more than the product does,
or hid the response controls on a phone. The landing page's wording is checked by reading it; these cases cover the app.

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-UX-REVa | Equivalence | Open an incident as an Engineer; read the page in document order, which is the order on a phone | The SLA clocks and the Acknowledge action come before the timeline and the investigation panels | `IncidentDetailPage.test.tsx` (Incident page order) | Automated |
| TC-UX-REVb | Equivalence | Read the sidebar's search button and press it | It reads "Search pages and actions" (it finds pages and actions, not records) and opens the command menu | `AppShell.test.tsx` (Sidebar) | Automated |
| TC-UX-REVc | Decision table | An Admin opens an incident whose service is hidden from the status page, then one whose service is on it | Hidden: the page says the service isn't on the public status page, links to Status pages, and offers no form; on the page: the form is offered | `IncidentDetailPage.test.tsx` (Public updates for a hidden service) | Automated |

### AI SRE hosted chat for the demo org (D37, NFR-12.1)

| ID | Technique | Input or condition | Expected | Test | Status |
| --- | --- | --- | --- | --- | --- |
| TC-D37a | Equivalence | Groq returns a plain chat answer with usage counts | Content, stop reason and token counts are mapped. The request uses the configured model and carries the Groq key as a bearer token. | `test_groq_provider.py` | Automated |
| TC-D37b | State | Groq requests a tool call and receives the result in the next turn | The call ID, tool name and decoded arguments are preserved. The next request includes the assistant's tool call and the matching `tool_call_id`. | `test_groq_provider.py` | Automated |
| TC-D37c | Negative | Groq times out or returns a failed status, malformed response or invalid tool arguments | The provider reports a timeout or provider error without exposing the API key or response body. | `test_groq_provider.py` | Automated |
| TC-D37d | Decision table | Provider unset, Groq fully configured, or Groq missing a required setting | Ollama remains the default. Groq is selected when configured. Incomplete Groq configuration fails at startup. | `test_provider_configuration.py` | Automated |
| TC-D37e | Resilience | Groq chat is configured and the Ollama embedding model is unavailable | The AI service reports ready for chat and still reports embedding availability. | `test_provider_configuration.py` | Automated |
| TC-D37f | Decision table | Service token unset, correct, missing or wrong | Default local calls remain open. With a token configured, protected routes reject missing or wrong tokens with 401 and accept the matching token. Health and readiness remain reachable. | `test_provider_configuration.py` | Automated |
| TC-D37g | Decision table | Backend sends a request with a configured or blank service token | The backend sends a bearer header only when the token is set. | `AiServiceHttpTest` | Automated |
| TC-D37h | Tenant isolation | A chat request is for the demo org, another org or lacks demo-org identity | The backend sends chat data only for the demo org. In Groq mode the AI service refuses missing or mismatched org IDs before calling the provider. | `AiServiceHttpTest`, `test_provider_configuration.py` | Automated |

---

## White-box testing

Two rule methods get basis path testing, done by their owners once the code exists:

| Method | Owner |
| --- | --- |
| The transition check (`from`, `to` → allowed or the reason it is not) | Utsav B (#84) |
| The SLA check (target, start, stop, now → running, met, or breached) | Utsav D and Manan |

For each one:
1. Work out the cyclomatic complexity, V(G) = decisions + 1.
2. List V(G) independent paths, and write one test per path. Name them here as `TC-WB-…`.
3. Check that JaCoCo shows every branch of the method covered.
4. Run PIT on the class and record the mutation score in the sprint's test report.

### The transition check: `TransitionPolicy.isLegal(from, to)` (#84)

Ten decisions: the two null checks, six branches of the seven-case `switch (from)`, and the two short-circuit ORs (INVESTIGATING and MONITORING), so V(G) = 10 + 1 = 11. The tests are in `TransitionPolicyTest.BasisPathTests` (Utsav B); the paths below are the basis set they cover.

| ID | Path | Expected | Test | Status |
| --- | --- | --- | --- | --- |
| TC-WB-01 | `from` is null | false | `path1_nullFromReturnsFalse` | Automated |
| TC-WB-02 | `to` is null | false | `path2_nullToReturnsFalse` | Automated |
| TC-WB-03 | OPEN | `to == ACKNOWLEDGED` | `path3_openToAcknowledgedReturnsTrue`, `path4_openToOtherReturnsFalse` | Automated |
| TC-WB-04 | ACKNOWLEDGED | `to == INVESTIGATING` | `path5_acknowledgedToInvestigatingReturnsTrue`, `path6_acknowledgedToOtherReturnsFalse` | Automated |
| TC-WB-05 | INVESTIGATING, `to == IDENTIFIED` | true, without the second test | `path7_investigatingToIdentifiedReturnsTrue` | Automated |
| TC-WB-06 | INVESTIGATING, `to != IDENTIFIED` | `to == MONITORING` | `path8_investigatingToMonitoringReturnsTrue`, `path9_investigatingToOtherReturnsFalse` | Automated |
| TC-WB-07 | IDENTIFIED | `to == MONITORING` | `path10_identifiedToMonitoringReturnsTrue`, `path11_identifiedToOtherReturnsFalse` | Automated |
| TC-WB-08 | MONITORING, `to == INVESTIGATING` | true, without the second test | `path12_monitoringToInvestigatingReturnsTrue` | Automated |
| TC-WB-09 | MONITORING, `to != INVESTIGATING` | `to == RESOLVED` | `path13_monitoringToResolvedReturnsTrue`, `path14_monitoringToOtherReturnsFalse` | Automated |
| TC-WB-10 | RESOLVED | `to == CLOSED` | `path15_resolvedToClosedReturnsTrue`, `path16_resolvedToOtherReturnsFalse` | Automated |
| TC-WB-11 | CLOSED | false | `path17_closedToAnyReturnsFalse` | Automated |
