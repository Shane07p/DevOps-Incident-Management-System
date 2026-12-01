package com.settle.incident.service;

import com.settle.audit.entity.AuditAction;
import com.settle.audit.entity.AuditItemType;
import com.settle.audit.service.AuditService;
import com.settle.auth.entity.AppUser;
import com.settle.auth.repository.AppUserRepository;
import com.settle.catalog.entity.ServiceEntity;
import com.settle.catalog.entity.Severity;
import com.settle.catalog.entity.SlaTarget;
import com.settle.catalog.service.OnCallService;
import com.settle.catalog.service.ServiceCatalogService;
import com.settle.common.error.ConflictException;
import com.settle.common.error.FieldValidationException;
import com.settle.common.error.NotFoundException;
import com.settle.common.tenancy.OrgContext;
import com.settle.deploy.dto.DeployResponse;
import com.settle.deploy.entity.Deployment;
import com.settle.deploy.repository.DeploymentRepository;
import com.settle.incident.dto.AcknowledgeRequest;
import com.settle.incident.dto.AssignRoleRequest;
import com.settle.incident.dto.CreateIncidentRequest;
import com.settle.incident.dto.IncidentResponse;
import com.settle.incident.dto.IncidentRolesDto;
import com.settle.incident.dto.IncidentSearchPageResponse;
import com.settle.incident.dto.IncidentSearchResult;
import com.settle.incident.dto.IncidentServiceDto;
import com.settle.incident.dto.IncidentSummaryResponse;
import com.settle.incident.dto.IncidentUserDto;
import com.settle.incident.dto.ReassignRequest;
import com.settle.incident.dto.TimelineEntryResponse;
import com.settle.incident.dto.SeverityChangeRequest;
import com.settle.incident.dto.TransitionRequest;
import com.settle.incident.entity.Incident;
import com.settle.incident.entity.IncidentRole;
import com.settle.incident.entity.IncidentStatus;
import com.settle.incident.entity.TimelineEntry;
import com.settle.incident.entity.TimelineEventType;
import com.settle.incident.repository.IncidentRepository;
import com.settle.incident.repository.IncidentSearchRow;
import com.settle.incident.repository.TimelineEntryRepository;
import com.settle.notification.entity.NotificationKind;
import com.settle.notification.service.NotificationService;
import com.settle.postmortem.service.PostmortemService;
import com.settle.deploy.entity.IncidentDeployment;
import com.settle.deploy.repository.IncidentDeploymentRepository;
import com.settle.org.entity.Membership;
import com.settle.org.repository.OrganizationRepository;
import com.settle.org.service.OrgMembers;
import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class IncidentService {

	private static final int SEARCH_PAGE_SIZE = 20;

	private static final String STALE_CHANGE = "This record was changed by another request; reload and try again";

	private final IncidentRepository incidentRepository;
	private final TimelineEntryRepository timelineEntryRepository;
	private final ServiceCatalogService serviceCatalogService;
	private final OnCallService onCallService;
	private final AppUserRepository appUserRepository;
	private final AuditService auditService;
	private final EscalationService escalationService;
	private final NotificationService notificationService;
	private final OrganizationRepository orgs;
	private final OrgMembers orgMembers;
	private final DeploymentRepository deploymentRepository;
	private final IncidentDeploymentRepository incidentDeploymentRepository;
	private final TransitionPolicy transitionPolicy;
	private final PostmortemService postmortemService;
	private final Clock clock;

	@Transactional
	public IncidentResponse createIncident(CreateIncidentRequest request, Long reporterUserId) {
		return createIncident(request, reporterUserId, null, null);
	}

	@Transactional
	public IncidentResponse createIncidentFromAlert(
			CreateIncidentRequest request,
			String correlationSource,
			String correlationKey
	) {
		return createIncident(request, null, correlationSource, correlationKey);
	}

	private IncidentResponse createIncident(
			CreateIncidentRequest request,
			Long reporterUserId,
			String correlationSource,
			String correlationKey
	) {
		AppUser reporter = null;
		if (reporterUserId != null) {
			reporter = appUserRepository.findById(reporterUserId)
					.orElseThrow(() -> new NotFoundException("User " + reporterUserId + " not found"));
		}

		ServiceEntity service = serviceCatalogService.requireForIncident(request.serviceId());

		// Copied now and never changed afterwards, even if the service's targets change.
		SlaTarget target = service.getTargets().get(request.severity());
		if (target == null) {
			throw new FieldValidationException("severity",
					"Service " + service.getName() + " has no SLA target for " + request.severity());
		}

		Instant now = clock.instant();

		Incident incident = new Incident(
				request.title(),
				request.description(),
				service,
				request.severity(),
				IncidentStatus.OPEN,
				reporter,
				now,
				target.getResponseMinutes(),
				target.getResolutionMinutes(),
				correlationSource,
				correlationKey
		);
		// Each org numbers its incidents from 1; the row lock serialises concurrent creations (D48).
		incident.assignNumber(orgs.findLockedById(OrgContext.current())
				.orElseThrow(() -> new IllegalStateException("No org for this request"))
				.takeIncidentNumber());
		// Whoever is on call now, or the service's fallback contact outside every shift (FR-15).
		AppUser assignee = onCallService.resolveAssignee(service, now);
		if (assignee != null) {
			incident.assignTo(assignee);
		}
		incident = incidentRepository.save(incident);

		String details = "Reported as " + request.severity() + " on " + service.getName();
		TimelineEntry timelineEntry = new TimelineEntry(
				incident,
				reporter,
				TimelineEventType.INCIDENT_CREATED,
				details,
				now
		);
		List<TimelineEntry> timeline = new ArrayList<>();
		timeline.add(timelineEntryRepository.save(timelineEntry));

		if (assignee != null) {
			// A system action, so there is no actor (FR-05.1).
			timeline.add(timelineEntryRepository.save(new TimelineEntry(
					incident,
					null,
					TimelineEventType.ASSIGNED,
					"Assigned to " + assignee.getDisplayName(),
					now
			)));
			// Same transaction as the incident, so it rolls back with it (FR-07.1, FR-07.8, D33).
			notificationService.createNotification(
					assignee,
					incident,
					NotificationKind.PAGE,
					"You have been assigned to incident " + incident.getReference() + ": " + incident.getTitle()
			);
		}

		auditService.record(
				reporter,
				AuditAction.INCIDENT_CREATED,
				AuditItemType.INCIDENT,
				incident.getId(),
				"Created incident " + incident.getReference() + " on service " + service.getName()
		);

		escalationService.createTaskForIncident(incident, now);

		return toResponse(incident, timeline);
	}

	@Transactional(readOnly = true)
	public IncidentResponse getIncident(Long id) {
		Incident incident = incidentRepository.findWithDetailsById(id)
				.orElseThrow(() -> new NotFoundException("Incident " + id + " not found"));
		List<TimelineEntry> timeline = timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(id);

		List<DeployResponse> deploys = deploymentRepository.findForIncident(incident).stream()
				.map(DeployResponse::from)
				.toList();

		return toResponse(incident, timeline, deploys);
	}

	@Transactional(readOnly = true)
	public List<IncidentSummaryResponse> listIncidents() {
		return incidentRepository.findAllByOrderByCreatedAtDescIdDesc()
				.stream()
				.map(i -> new IncidentSummaryResponse(
						i.getId(),
						i.getReference(),
						i.getTitle(),
						i.getService().getName(),
						i.getSeverity(),
						i.getStatus(),
						i.getCreatedAt(),
						i.getResponseDueAt(),
						i.getResolutionDueAt(),
						i.getVersion(),
						toUserDto(i.getAssignee()),
						i.getAcknowledgedAt(),
						i.getResolvedAt()
				))
				.toList();
	}

	/**
	 * Searches the current organization's incident text and applies the optional filters.
	 *
	 * @param query keyword or PostgreSQL web-search query
	 * @param serviceId optional service filter
	 * @param severity optional severity filter
	 * @param status optional incident-status filter
	 * @param page zero-based page number
	 * @return the matching incidents and pagination metadata
	 */
	@Transactional(readOnly = true)
	public IncidentSearchPageResponse searchIncidents(
			String query,
			Long serviceId,
			Severity severity,
			IncidentStatus status,
			int page
	) {
		if (page < 0) {
			throw new FieldValidationException("page", "must not be negative");
		}

		String severityName = severity != null ? severity.name() : null;
		String statusName = status != null ? status.name() : null;
		PageRequest pageRequest = PageRequest.of(page, SEARCH_PAGE_SIZE);
		Page<IncidentSearchRow> result = query == null || query.isBlank()
				? incidentRepository.searchWithoutKeyword(
						OrgContext.current(), serviceId, severityName, statusName, pageRequest)
				: incidentRepository.search(
						query.trim(), OrgContext.current(), serviceId, severityName, statusName, pageRequest);

		return new IncidentSearchPageResponse(
				result.getContent().stream().map(IncidentService::toSearchResult).toList(),
				result.getNumber(),
				result.getSize(),
				result.getTotalElements(),
				result.getTotalPages());
	}

	/** Maps a database search row to a response and identifies every matching field. */
	private static IncidentSearchResult toSearchResult(IncidentSearchRow row) {
		List<String> matchedIn = new ArrayList<>(3);
		if (Boolean.TRUE.equals(row.getTitleMatch())) {
			matchedIn.add("title");
		}
		if (Boolean.TRUE.equals(row.getDescriptionMatch())) {
			matchedIn.add("description");
		}
		if (Boolean.TRUE.equals(row.getTimelineMatch())) {
			matchedIn.add("timeline");
		}
		return new IncidentSearchResult(
				row.getIncidentId(),
				Incident.reference(row.getIncidentNumber()),
				row.getServiceId(),
				row.getTitle(),
				row.getServiceName(),
				Severity.valueOf(row.getSeverity()),
				IncidentStatus.valueOf(row.getStatus()),
				row.getCreatedAt(),
				List.copyOf(matchedIn));
	}

	/** Maps an incident and its append-only timeline, including correction links, to API data. */
	private static IncidentResponse toResponse(Incident incident, List<TimelineEntry> timeline) {
		return toResponse(incident, timeline, List.of());
	}

	private static IncidentResponse toResponse(
			Incident incident,
			List<TimelineEntry> timeline,
			List<DeployResponse> deploys
	) {
		IncidentServiceDto serviceDto = new IncidentServiceDto(
				incident.getService().getId(),
				incident.getService().getName()
		);
		IncidentUserDto reporterDto = toUserDto(incident.getReporter());
		IncidentUserDto assigneeDto = toUserDto(incident.getAssignee());
		IncidentRolesDto rolesDto = new IncidentRolesDto(toUserDto(incident.getComms()), toUserDto(incident.getOps()));

		List<TimelineEntryResponse> timelineResponses = timeline.stream()
				.map(t -> new TimelineEntryResponse(
						t.getId(),
						t.getEventType(),
						t.getActor() != null ? t.getActor().getDisplayName() : null,
						t.getDetails(),
						t.getRecordedAt(),
						t.getCorrectsEntry() != null ? t.getCorrectsEntry().getId() : null
				))
				.toList();

		return new IncidentResponse(
				incident.getId(),
				incident.getReference(),
				incident.getTitle(),
				incident.getDescription(),
				serviceDto,
				incident.getSeverity(),
				incident.getStatus(),
				incident.getVersion(),
				reporterDto,
				assigneeDto,
				rolesDto,
				roleWarning(incident),
				incident.getCreatedAt(),
				incident.getResponseTargetMinutes(),
				incident.getResolutionTargetMinutes(),
				incident.getResponseDueAt(),
				incident.getResolutionDueAt(),
				incident.getAcknowledgedAt(),
				incident.getResolvedAt(),
				timelineResponses,
				deploys
		);
	}

	/**
	 * Warns, without refusing, while one person holds more than one incident role on a SEV1 or SEV2
	 * incident (FR-05.5). Worked out from the incident as it stands, so a reassignment that makes the
	 * Lead also Comms or Ops shows it too. Null when there is nothing to warn about.
	 */
	private static String roleWarning(Incident incident) {
		if (incident.getSeverity() != Severity.SEV1 && incident.getSeverity() != Severity.SEV2) {
			return null;
		}
		for (IncidentRole role : IncidentRole.values()) {
			AppUser person = incident.getRoleUser(role);
			if (person == null) {
				continue;
			}
			List<String> held = Arrays.stream(IncidentRole.values())
					.filter(r -> incident.getRoleUser(r) != null && incident.getRoleUser(r).getId().equals(person.getId()))
					.map(IncidentService::roleName)
					.toList();
			if (held.size() > 1) {
				String roles = held.size() == 2 ? held.get(0) + " and " + held.get(1) : "Lead, Comms and Ops";
				return "%s holds %s on this %s incident".formatted(person.getDisplayName(), roles, incident.getSeverity());
			}
		}
		return null;
	}

	private static String roleName(IncidentRole role) {
		return switch (role) {
			case LEAD -> "Lead";
			case COMMS -> "Comms";
			case OPS -> "Ops";
		};
	}

	private static IncidentUserDto toUserDto(AppUser user) {
		return user != null ? new IncidentUserDto(user.getId(), user.getDisplayName()) : null;
	}

	/** Persists a comment as an independent timeline insert, including for closed incidents. */
	@Transactional
	public TimelineEntryResponse addComment(Long incidentId, String comment, Long actorId, boolean viaMcp) {
		Incident incident = requireIncident(incidentId);
		AppUser actor = requireActor(actorId);
		String details = viaMcp ? comment + " (via MCP)" : comment;
		TimelineEntry entry = timelineEntryRepository.save(new TimelineEntry(
				incident,
				actor,
				TimelineEventType.COMMENT,
				details,
				clock.instant()
		));
		if (viaMcp) {
			auditService.record(
					actor,
					AuditAction.INCIDENT_COMMENT_ADDED,
					AuditItemType.INCIDENT,
					incident.getId(),
					details
			);
		}
		return toTimelineEntryResponse(entry);
	}

	/** Adds an evidence link without changing incident version or status. */
	@Transactional
	public TimelineEntryResponse addEvidence(Long incidentId, String url, String label, Long actorId) {
		// EvidenceRequest already refuses a blank URL or label.
		String normalizedUrl = url.trim();
		URI uri;
		try {
			uri = URI.create(normalizedUrl);
		} catch (IllegalArgumentException ex) {
			throw new FieldValidationException("url", "Invalid URL");
		}
		String scheme = uri.getScheme();
		if (scheme == null
				|| !(scheme.equalsIgnoreCase("http") || scheme.equalsIgnoreCase("https"))
				|| uri.getHost() == null || uri.getHost().isBlank()
				|| uri.getUserInfo() != null) {
			throw new FieldValidationException("url", "Only valid http and https links are allowed");
		}
		Incident incident = requireIncident(incidentId);
		AppUser actor = requireActor(actorId);
		String details = label.trim() + ": " + normalizedUrl;
		TimelineEntry entry = timelineEntryRepository.save(new TimelineEntry(
				incident, actor, TimelineEventType.EVIDENCE_ADDED, details, clock.instant()));
		return toTimelineEntryResponse(entry);
	}

	/** Appends an attributed correction while preserving the original timeline entry. */
	@Transactional
	public TimelineEntryResponse correctTimelineEntry(
			Long incidentId, Long entryId, String details, Long actorId) {
		Incident incident = requireIncident(incidentId);
		TimelineEntry original = timelineEntryRepository.findByIdAndIncidentId(entryId, incidentId)
				.orElseThrow(() -> new NotFoundException(
						"Timeline entry " + entryId + " not found for incident " + incidentId));
		AppUser actor = requireActor(actorId);
		TimelineEntry correction = timelineEntryRepository.save(new TimelineEntry(
				incident,
				actor,
				TimelineEventType.CORRECTION,
				details,
				clock.instant(),
				original
		));
		return toTimelineEntryResponse(correction);
	}

	/**
	 * Links a deployment to an incident and writes one timeline entry (#152). Linking it again changes nothing and
	 * answers with that entry. The incident's row lock makes links to one incident take turns, so the check sees a
	 * link committed a moment before; the unique (incident, deployment) key is the last guard.
	 */
	@Transactional
	public TimelineEntryResponse linkDeployment(Long incidentId, Long deployId, Long actorId) {
		Incident incident = requireIncidentForUpdate(incidentId);
		AppUser actor = requireActor(actorId);
		Deployment deployment = deploymentRepository.findById(deployId)
				.orElseThrow(() -> new NotFoundException("Deployment " + deployId + " not found"));

		// The version and commit never change; the service's name can, so a repeat matches on these two.
		String linked = "Linked deployment " + deployment.getVersion() + " (" + deployment.getCommit() + ")";
		if (incidentDeploymentRepository.existsByIncidentIdAndDeploymentId(incidentId, deployId)) {
			return timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(incidentId).stream()
					.filter(entry -> entry.getEventType() == TimelineEventType.DEPLOY_LINKED
							&& entry.getDetails().startsWith(linked))
					.findFirst()
					.map(IncidentService::toTimelineEntryResponse)
					.orElseThrow(() -> new IllegalStateException(
							"Deployment " + deployId + " is linked to incident " + incidentId + " without a timeline entry"));
		}

		Instant now = clock.instant();
		incidentDeploymentRepository.save(new IncidentDeployment(incident, deployment, now));
		TimelineEntry entry = timelineEntryRepository.save(new TimelineEntry(
				incident,
				actor,
				TimelineEventType.DEPLOY_LINKED,
				linked + " for " + deployment.getService().getName(),
				now
		));
		return toTimelineEntryResponse(entry);
	}

	/**
	 * Acknowledges an OPEN incident (US-08, FR-06, FR-07.4, FR-16.2).
	 * Sets status to ACKNOWLEDGED, makes the acknowledger the assignee, records the timeline entry,
	 * stops the response clock, and cancels pending escalation.
	 */
	@Transactional
	public IncidentResponse acknowledgeIncident(Long incidentId, AcknowledgeRequest request, Long actorId, boolean viaMcp) {
		Incident incident = requireIncident(incidentId);
		requireVersion(incident, request.expectedVersion());

		if (incident.getStatus() != IncidentStatus.OPEN) {
			throw new ConflictException("Cannot acknowledge an incident in " + incident.getStatus() + " status");
		}

		AppUser actor = requireActor(actorId);
		Instant now = clock.instant();

		incident.acknowledge(actor, now);

		incident = incidentRepository.saveAndFlush(incident);

		escalationService.cancelTaskForIncident(incidentId, now);

		String details = "Acknowledged by " + actor.getDisplayName() + (viaMcp ? " via MCP" : "");
		TimelineEntry timelineEntry = new TimelineEntry(
				incident,
				actor,
				TimelineEventType.ACKNOWLEDGED,
				details,
				now
		);
		timelineEntryRepository.save(timelineEntry);

		if (viaMcp) {
			auditService.record(
					actor,
					AuditAction.INCIDENT_ACKNOWLEDGED,
					AuditItemType.INCIDENT,
					incident.getId(),
					"Acknowledged via MCP by " + actor.getDisplayName()
			);
		}

		List<TimelineEntry> timeline = timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(incidentId);
		return toResponse(incident, timeline);
	}

	/**
	 * Transitions an incident to a new legal status (FR-06, US-10).
	 * Enforces legal transitions, optimistic locking, non-blank recovery notes for RESOLVED,
	 * appends a timeline entry with authenticated actor and timestamp, and returns the updated incident.
	 */
	@Transactional
	public IncidentResponse transitionIncident(Long incidentId, TransitionRequest request, Long actorId) {
		Incident incident = requireIncident(incidentId);
		requireVersion(incident, request.expectedVersion());

		IncidentStatus currentStatus = incident.getStatus();
		IncidentStatus newStatus = request.status();

		// OPEN -> ACKNOWLEDGED is legal, but only through POST /acknowledge (#83), which makes the acknowledger the
		// Lead, stops the response clock, and cancels escalation; one path keeps those rules in one place.
		if (newStatus == IncidentStatus.ACKNOWLEDGED) {
			throw new ConflictException("Acknowledge the incident instead");
		}

		if (!transitionPolicy.isLegal(currentStatus, newStatus)) {
			throw new ConflictException("Cannot transition incident from " + currentStatus + " to " + newStatus);
		}

		// D17: a SEV1 or SEV2 incident closes only with a REVIEWED postmortem; SEV3 and SEV4 close without one.
		if (newStatus == IncidentStatus.CLOSED) {
			postmortemService.requireReviewedForClosure(incident);
		}

		if (newStatus == IncidentStatus.RESOLVED) {
			if (request.note() == null || request.note().isBlank()) {
				throw new FieldValidationException("note", "A recovery note is required to resolve an incident");
			}
		}

		AppUser actor = requireActor(actorId);
		Instant now = clock.instant();

		incident.transitionTo(newStatus, now);

		incident = incidentRepository.saveAndFlush(incident);

		// The note goes on the timeline with any move, not only RESOLVED.
		String transitionDetails = "Status changed from " + currentStatus + " to " + newStatus;
		if (request.note() != null && !request.note().isBlank()) {
			transitionDetails += ": " + request.note().trim();
		}

		TimelineEntry statusTimelineEntry = new TimelineEntry(
				incident,
				actor,
				TimelineEventType.STATUS_CHANGED,
				transitionDetails,
				now
		);
		timelineEntryRepository.save(statusTimelineEntry);

		List<TimelineEntry> updatedTimeline = timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(incidentId);
		return toResponse(incident, updatedTimeline);
	}

	/**
	 * Changes an incident's severity with a reason (FR-04.2). The SLA targets and due times copied at creation stay as
	 * they were; the change and its reason go on the timeline.
	 */
	@Transactional
	public IncidentResponse changeSeverity(Long incidentId, SeverityChangeRequest request, Long actorId) {
		Incident incident = requireIncident(incidentId);
		requireVersion(incident, request.expectedVersion());
		if (incident.getStatus() == IncidentStatus.CLOSED) {
			throw new ConflictException("Cannot change severity on a closed incident");
		}
		Severity previous = incident.getSeverity();
		if (previous == request.severity()) {
			throw new ConflictException("The incident is already " + previous);
		}
		AppUser actor = requireActor(actorId);
		Instant now = clock.instant();
		incident.changeSeverity(request.severity());
		incident = incidentRepository.saveAndFlush(incident);
		timelineEntryRepository.save(new TimelineEntry(incident, actor, TimelineEventType.SEVERITY_CHANGED,
				"Severity changed from " + previous + " to " + request.severity() + ": " + request.reason().trim(), now));
		return toResponse(incident, timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(incidentId));
	}

	/** Reassigns an active incident, records a timeline entry, and notifies the new assignee. */
	@Transactional
	public IncidentResponse reassignIncident(Long incidentId, ReassignRequest request, Long actorId) {
		Incident incident = requireIncident(incidentId);
		requireVersion(incident, request.expectedVersion());

		if (incident.getStatus() == IncidentStatus.CLOSED) {
			throw new ConflictException("Cannot reassign a closed incident");
		}

		Membership assigneeMember = orgMembers.find(request.assigneeId())
				.orElseThrow(() -> new FieldValidationException("assigneeId", "Assignee user not found"));

		if (!assigneeMember.isEnabled()) {
			throw new FieldValidationException("assigneeId", "Assignee must be an enabled user");
		}

		AppUser newAssignee = assigneeMember.getUser();

		if (incident.getAssignee() != null && incident.getAssignee().getId().equals(newAssignee.getId())) {
			throw new FieldValidationException("assigneeId", "Already assigned to this person");
		}

		AppUser actor = requireActor(actorId);

		String previousName = incident.getAssignee() != null ? incident.getAssignee().getDisplayName() : "unassigned";
		String newName = newAssignee.getDisplayName();

		incident.assignTo(newAssignee);
		incident = incidentRepository.saveAndFlush(incident);

		Instant now = clock.instant();
		String details = "Reassigned from " + previousName + " to " + newName;
		TimelineEntry timelineEntry = new TimelineEntry(
				incident,
				actor,
				TimelineEventType.REASSIGNED,
				details,
				now
		);
		timelineEntryRepository.save(timelineEntry);

		notificationService.createNotification(
				newAssignee,
				incident,
				NotificationKind.REASSIGNMENT,
				"You have been assigned to incident " + incident.getReference() + ": " + incident.getTitle()
		);

		List<TimelineEntry> timeline = timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(incidentId);
		return toResponse(incident, timeline);
	}

	/**
	 * Gives Comms or Ops to an enabled member of the org (D39, FR-05.4). The Lead is the assignee, so
	 * it changes through {@link #reassignIncident}. Never restarts a clock. The response carries the
	 * FR-05.5 warning when one person now holds more than one role on a SEV1 or SEV2 incident.
	 */
	@Transactional
	public IncidentResponse assignRole(Long incidentId, AssignRoleRequest request, Long actorId) {
		if (request.role() == IncidentRole.LEAD) {
			throw new FieldValidationException("role",
					"The Lead is the assignee: change it with PUT /api/incidents/" + incidentId + "/assignee");
		}

		Incident incident = requireIncident(incidentId);
		requireVersion(incident, request.expectedVersion());

		if (incident.getStatus() == IncidentStatus.CLOSED) {
			throw new ConflictException("Cannot change roles on a closed incident");
		}

		Membership targetMember = orgMembers.find(request.userId())
				.orElseThrow(() -> new FieldValidationException("userId", "User not found"));

		if (!targetMember.isEnabled()) {
			throw new FieldValidationException("userId", "User must be an enabled member");
		}

		AppUser newRoleUser = targetMember.getUser();
		AppUser actor = requireActor(actorId);

		AppUser previousUser = incident.getRoleUser(request.role());
		if (previousUser != null && previousUser.getId().equals(newRoleUser.getId())) {
			throw new FieldValidationException("userId", "Already assigned to this role");
		}

		String previousName = previousUser != null ? previousUser.getDisplayName() : null;

		incident.assignRole(request.role(), newRoleUser);

		incident = incidentRepository.saveAndFlush(incident);

		Instant now = clock.instant();
		String details = previousUser == null
				? "Assigned " + request.role() + " to " + newRoleUser.getDisplayName()
				: "Assigned " + request.role() + " from " + previousName + " to " + newRoleUser.getDisplayName();

		TimelineEntry timelineEntry = new TimelineEntry(
				incident,
				actor,
				TimelineEventType.ROLE_ASSIGNED,
				details,
				now
		);
		timelineEntryRepository.save(timelineEntry);

		notificationService.createNotification(
				newRoleUser,
				incident,
				NotificationKind.ROLE_ASSIGNMENT,
				"You have been assigned the role " + request.role() + " on incident " + incident.getReference() + ": " + incident.getTitle()
		);

		List<TimelineEntry> timeline = timelineEntryRepository.findAllByIncidentIdOrderByRecordedAtAscIdAsc(incidentId);
		return toResponse(incident, timeline);
	}

	/**
	 * Refuses a change made from an older view of the incident, rather than applying it over a change
	 * committed since (NFR-11.2, architecture.md section 7). The row's own version check still catches
	 * two changes that overlap in time: {@code saveAndFlush} then throws OptimisticLockingFailureException,
	 * which ApiExceptionHandler answers with the same 409.
	 */
	private static void requireVersion(Incident incident, long expectedVersion) {
		if (incident.getVersion() != expectedVersion) {
			throw new ConflictException(STALE_CHANGE);
		}
	}

	private Incident requireIncident(Long incidentId) {
		return incidentRepository.findById(incidentId)
				.orElseThrow(() -> new NotFoundException("Incident " + incidentId + " not found"));
	}

	private Incident requireIncidentForUpdate(Long incidentId) {
		return incidentRepository.findByIdForUpdate(incidentId)
				.orElseThrow(() -> new NotFoundException("Incident " + incidentId + " not found"));
	}

	private AppUser requireActor(Long actorId) {
		return appUserRepository.findById(actorId)
				.orElseThrow(() -> new NotFoundException("User " + actorId + " not found"));
	}

	private static TimelineEntryResponse toTimelineEntryResponse(TimelineEntry entry) {
		return new TimelineEntryResponse(
				entry.getId(),
				entry.getEventType(),
				entry.getActor() != null ? entry.getActor().getDisplayName() : null,
				entry.getDetails(),
				entry.getRecordedAt(),
				entry.getCorrectsEntry() != null ? entry.getCorrectsEntry().getId() : null
		);
	}

}
