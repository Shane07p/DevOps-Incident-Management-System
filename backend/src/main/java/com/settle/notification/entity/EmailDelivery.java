package com.settle.notification.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.TenantId;

/** Durable outcome of consuming one notification message. */
@Entity
@Table(name = "email_delivery")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class EmailDelivery {

	public enum Status { SENT, SKIPPED, FAILED }

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	private Long id;

	@TenantId
	@Column(name = "org_id", nullable = false, updatable = false)
	private Long orgId;

	@Column(name = "message_id", nullable = false, unique = true, length = 128)
	private String messageId;

	@Column(name = "notification_id", nullable = false)
	private Long notificationId;

	@Enumerated(EnumType.STRING)
	@Column(nullable = false, length = 20)
	private Status status;

	@Column(name = "sent_at")
	private Instant sentAt;

	public EmailDelivery(String messageId, long notificationId, Status status, Instant sentAt) {
		this.messageId = messageId;
		this.notificationId = notificationId;
		this.status = status;
		this.sentAt = sentAt;
	}
}
