package com.settle.notification.dto;

import com.settle.catalog.entity.Severity;
import com.settle.notification.entity.NotificationKind;

/** Snapshot of the notification. The worker resolves the current address inside the org. */
public record NotificationCreated(
		long notificationId,
		long orgId,
		long recipientUserId,
		NotificationKind kind,
		Long incidentId,
		String incidentReference,
		String title,
		Severity severity,
		String message
) {
	public static final String EVENT_TYPE = "NOTIFICATION_CREATED";
}
