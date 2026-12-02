package com.settle.notification.email;

import static org.springframework.web.util.HtmlUtils.htmlEscape;

import com.settle.common.config.MessagingConfig;
import com.settle.common.tenancy.OrgContext;
import com.settle.incident.service.OutboxRelay;
import com.settle.notification.dto.NotificationCreated;
import com.settle.notification.entity.EmailDelivery;
import com.settle.notification.entity.EmailDelivery.Status;
import com.settle.notification.repository.EmailDeliveryRepository;
import com.settle.notification.repository.NotificationRepository;
import com.settle.org.entity.Membership;
import com.settle.org.entity.Organization;
import com.settle.org.repository.OrganizationRepository;
import com.settle.org.service.OrgMembers;
import java.time.Clock;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import lombok.extern.slf4j.Slf4j;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.retry.MessageRecoverer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnExpression;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

/** Delivers committed notifications, with short database transactions either side of the HTTP call. */
@Slf4j
@Component
@ConditionalOnExpression("!'${spring.rabbitmq.addresses:}'.isBlank()")
public class EmailWorker implements MessageRecoverer {

	private final ResendEmailClient client;
	private final EmailDeliveryRepository deliveries;
	private final NotificationRepository notifications;
	private final OrgMembers members;
	private final OrganizationRepository organizations;
	// Sign-up is open and addresses are never verified, so only these orgs (slugs, or "*") get email (D47).
	private final Set<String> allowedOrgs;
	private final JsonMapper json;
	private final Clock clock;
	private final TransactionTemplate transactions;
	private final String publicUrl;

	public EmailWorker(ResendEmailClient client, EmailDeliveryRepository deliveries, NotificationRepository notifications,
			OrgMembers members, OrganizationRepository organizations, JsonMapper json, Clock clock,
			PlatformTransactionManager transactionManager, @Value("${app.email.public-url}") String publicUrl,
			@Value("${app.email.allowed-orgs:}") String allowedOrgs) {
		this.client = client;
		this.deliveries = deliveries;
		this.notifications = notifications;
		this.members = members;
		this.organizations = organizations;
		this.allowedOrgs = Arrays.stream(allowedOrgs.split(",")).map(String::strip).filter(slug -> !slug.isEmpty())
				.collect(Collectors.toUnmodifiableSet());
		this.json = json;
		this.clock = clock;
		this.transactions = new TransactionTemplate(transactionManager);
		this.publicUrl = publicUrl.strip().replaceAll("/+$", "");
	}

	@RabbitListener(queues = MessagingConfig.EMAIL_QUEUE, concurrency = "1")
	public void deliver(Message message) {
		NotificationCreated event = decode(message);
		String messageId = message.getMessageProperties().getMessageId();
		OrgContext.runAs(event.orgId(), () -> {
			String address = transactions.execute(tx -> prepare(event, messageId));
			if (address != null) {
				send(event, messageId, address);
				record(event, messageId, Status.SENT);
			}
			return null;
		});
	}

	private String prepare(NotificationCreated event, String messageId) {
		var existing = deliveries.findByMessageId(messageId);
		if (existing.isPresent()) {
			if (existing.get().getStatus() == Status.FAILED) {
				throw new AmqpRejectAndDontRequeueException("Notification email delivery already failed");
			}
			return null;
		}
		// Check the persisted notification in this tenant before resolving a global user ID.
		notifications.findById(event.notificationId())
				.filter(n -> n.getRecipient().getId().equals(event.recipientUserId()))
				.orElseThrow(() -> new AmqpRejectAndDontRequeueException("Notification email recipient does not match"));
		String address = client.isEnabled() && allowed(event.orgId())
				? members.find(event.recipientUserId()).filter(Membership::isEnabled)
						.map(m -> m.getUser().getEmail()).orElse(null)
				: null;
		if (address == null) {
			deliveries.save(new EmailDelivery(messageId, event.notificationId(), Status.SKIPPED, null));
		}
		return address;
	}

	private boolean allowed(long orgId) {
		return allowedOrgs.contains("*")
				|| organizations.findById(orgId).map(Organization::getSlug).filter(allowedOrgs::contains).isPresent();
	}

	private void send(NotificationCreated event, String messageId, String address) {
		String subject = "[Settle] Notification";
		String text = event.message();
		String html = "<p>" + htmlEscape(event.message()) + "</p>";
		if (event.incidentId() != null) {
			subject = "[Settle] " + event.incidentReference() + " " + event.title();
			String link = publicUrl + "/incidents/" + event.incidentId();
			text += "\n\nSeverity: " + event.severity() + "\n" + link;
			html += "<p>Severity: " + event.severity() + "</p><p><a href=\"" + htmlEscape(link) + "\">Open incident</a></p>";
		}
		client.send(messageId, address, subject, text, html);
	}

	/** Spring AMQP invokes this after the configured attempts, before rejecting to the dead-letter exchange. */
	@Override
	public void recover(Message message, Throwable failure) {
		if (NestedExceptionUtils.getMostSpecificCause(failure) instanceof ResendEmailClient.SendFailed sendFailed) {
			NotificationCreated event = decode(message);
			OrgContext.runAs(event.orgId(), () -> {
				record(event, message.getMessageProperties().getMessageId(), Status.FAILED);
				return null;
			});
			log.warn("Email delivery for notification {} failed: {}", event.notificationId(), sendFailed.getMessage());
		}
		throw new AmqpRejectAndDontRequeueException("Notification email delivery rejected");
	}

	private void record(NotificationCreated event, String messageId, Status status) {
		transactions.executeWithoutResult(tx -> deliveries.save(
				new EmailDelivery(messageId, event.notificationId(), status, status == Status.SENT ? clock.instant() : null)));
	}

	private NotificationCreated decode(Message message) {
		var properties = message.getMessageProperties();
		String messageId = properties.getMessageId();
		Object orgHeader = properties.getHeader(OutboxRelay.ORG_HEADER);
		try {
			NotificationCreated event = json.readValue(message.getBody(), NotificationCreated.class);
			if (messageId != null && messageId.matches("outbox-[0-9]{1,19}")
					&& orgHeader instanceof Number org && org.longValue() > 0 && event != null && event.orgId() == org.longValue()) {
				return event;
			}
		}
		catch (JacksonException e) {
			throw new AmqpRejectAndDontRequeueException("Invalid notification email payload");
		}
		throw new AmqpRejectAndDontRequeueException("Invalid notification email headers");
	}
}
