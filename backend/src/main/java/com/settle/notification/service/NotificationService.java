package com.settle.notification.service;

import com.settle.auth.entity.AppUser;
import com.settle.common.error.NotFoundException;
import com.settle.common.tenancy.OrgContext;
import com.settle.incident.entity.Incident;
import com.settle.incident.entity.Outbox;
import com.settle.incident.repository.OutboxRepository;
import com.settle.notification.dto.NotificationCreated;
import com.settle.notification.dto.NotificationListResponse;
import com.settle.notification.dto.NotificationResponse;
import com.settle.notification.entity.Notification;
import com.settle.notification.entity.NotificationKind;
import com.settle.notification.repository.NotificationRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service
@RequiredArgsConstructor
public class NotificationService {

	private final NotificationRepository notificationRepository;
	private final OutboxRepository outboxRepository;
	private final JsonMapper jsonMapper;
	private final Clock clock;

	/**
	 * Creates a notification inside the caller's transaction, so it rolls back with the change it reports
	 * (FR-07.8, D33). The email event rolls back with the in-app notification (FR-07.2, D47).
	 */
	@Transactional(propagation = Propagation.MANDATORY)
	public Notification createNotification(AppUser recipient, Incident incident, NotificationKind kind, String message) {
		Instant now = clock.instant();
		Notification notification = notificationRepository.save(new Notification(recipient, incident, kind, message, now));
		NotificationCreated event = new NotificationCreated(notification.getId(), OrgContext.current(), recipient.getId(), kind,
				incident == null ? null : incident.getId(), incident == null ? null : incident.getReference(),
				incident == null ? null : incident.getTitle(), incident == null ? null : incident.getSeverity(), message);
		outboxRepository.save(new Outbox("NOTIFICATION", notification.getId(), NotificationCreated.EVENT_TYPE,
				jsonMapper.writeValueAsString(event), now));
		return notification;
	}

	@Transactional(readOnly = true)
	public NotificationListResponse getNotificationsForUser(Long userId) {
		List<Notification> notifications = notificationRepository
				.findAllByRecipientIdOrderByCreatedAtDescIdDesc(userId);
		long unreadCount = notificationRepository.countUnreadByRecipientId(userId);

		List<NotificationResponse> responses = notifications.stream()
				.map(this::toResponse)
				.toList();
		return new NotificationListResponse(responses, unreadCount);
	}

	@Transactional
	public NotificationResponse markAsRead(Long notificationId, Long userId) {
		Notification notification = notificationRepository.findById(notificationId)
				.orElseThrow(() -> new NotFoundException("Notification " + notificationId + " not found"));

		if (!notification.getRecipient().getId().equals(userId)) {
			// Return 404 so the caller cannot discover that the notification exists (user isolation).
			throw new NotFoundException("Notification " + notificationId + " not found");
		}

		notification.markRead(clock.instant());
		return toResponse(notification);
	}

	private NotificationResponse toResponse(Notification notification) {
		Long incidentId = notification.getIncident() != null ? notification.getIncident().getId() : null;
		return new NotificationResponse(
				notification.getId(),
				incidentId,
				notification.getMessage(),
				notification.getCreatedAt(),
				notification.getReadAt()
		);
	}
}
