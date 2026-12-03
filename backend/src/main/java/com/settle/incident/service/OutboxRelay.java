package com.settle.incident.service;

import com.settle.common.config.MessagingConfig;
import com.settle.common.tenancy.OrgContext;
import com.settle.incident.entity.Outbox;
import com.settle.incident.entity.OutboxStatus;
import com.settle.incident.repository.OutboxRepository;
import com.settle.notification.dto.NotificationCreated;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.autoconfigure.condition.ConditionalOnExpression;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Sends PENDING outbox events to RabbitMQ, oldest first (D24, #82). An event is marked SENT only after
 * the broker confirms it and routed it to a queue. Consumers dedupe by message id.
 * Runs only when {@code RABBITMQ_URL} is set; otherwise the events wait in the outbox.
 */
@Slf4j
@Component
@RequiredArgsConstructor
@ConditionalOnExpression("!'${spring.rabbitmq.addresses:}'.isBlank()")
public class OutboxRelay {

	/** Message header with the id of the org the event belongs to (D48). */
	public static final String ORG_HEADER = "orgId";

	private static final long CONFIRM_TIMEOUT_MS = 5_000;

	private final OutboxRepository outboxRepository;
	private final RabbitTemplate rabbitTemplate;
	private final Clock clock;

	/**
	 * Why the broker refused the last event, until one goes through again (#296). The same reason on later
	 * passes logs at DEBUG, so a broker with no queue bound does not fill the log with one WARN a pass.
	 */
	private volatile String refusal;

	@Scheduled(initialDelayString = "${app.outbox.relay-delay-ms}", fixedDelayString = "${app.outbox.relay-delay-ms}")
	public void relayPending() {
		int sent = relayOnce();
		if (sent > 0) {
			log.info("Outbox relay sent {} event(s) to RabbitMQ", sent);
		}
	}

	/** One pass: sends what is PENDING until the broker refuses one, which waits for the next pass. */
	public int relayOnce() {
		// The outbox of every org (D48); each message says which org it belongs to.
		return OrgContext.runAsRoot(this::relayPendingEvents);
	}

	private int relayPendingEvents() {
		int sent = 0;
		// Old escalation events have no consumer. Leave their history intact and relay the supported event type.
		for (Outbox event : outboxRepository.findTop50ByStatusAndEventTypeOrderByCreatedAtAscIdAsc(
				OutboxStatus.PENDING, NotificationCreated.EVENT_TYPE)) {
			String refused = publish(event);
			if (refused != null) {
				logRefusal(event, refused);
				return sent;
			}
			if (refusal != null) {
				log.info("RabbitMQ is taking outbox events again (it had refused them: {})", refusal);
				refusal = null;
			}
			outboxRepository.markSent(event.getId(), clock.instant());
			sent++;
		}
		return sent;
	}

	/** WARN when a refusal starts or its reason changes; DEBUG while the same reason repeats. Events stay PENDING either way. */
	private void logRefusal(Outbox event, String reason) {
		if (reason.equals(refusal)) {
			log.debug("RabbitMQ is still refusing outbox events; event {} stays PENDING: {}", event.getId(), reason);
			return;
		}
		refusal = reason;
		log.warn("RabbitMQ did not take outbox event {}; it stays PENDING until the next pass: {}", event.getId(), reason);
	}

	/**
	 * Null once the broker has confirmed the event and routed it to a queue; otherwise why not. The
	 * publish is mandatory, so an event no queue is bound for comes back as returned: a confirm alone
	 * would only say the exchange took it, and then dropped it.
	 */
	private String publish(Outbox event) {
		CorrelationData correlation = new CorrelationData("outbox-" + event.getId());
		try {
			rabbitTemplate.send(MessagingConfig.EVENTS_EXCHANGE, routingKey(event.getEventType()), toMessage(event), correlation);
			CorrelationData.Confirm confirm = correlation.getFuture().get(CONFIRM_TIMEOUT_MS, TimeUnit.MILLISECONDS);
			if (!confirm.ack()) {
				return "not confirmed: " + confirm.reason();
			}
			// Spring AMQP sets a return on the correlation before it completes the confirm.
			if (correlation.getReturned() != null) {
				return "no queue is bound for " + correlation.getReturned().getRoutingKey();
			}
			return null;
		}
		catch (AmqpException | ExecutionException | TimeoutException e) {
			return e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName();
		}
		catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			return "interrupted";
		}
	}

	/** NOTIFICATION_CREATED becomes notification.created. */
	public static String routingKey(String eventType) {
		return eventType.toLowerCase(Locale.ROOT).replace('_', '.');
	}

	private static Message toMessage(Outbox event) {
		return MessageBuilder.withBody(event.getPayload().getBytes(StandardCharsets.UTF_8))
				.setContentType(MessageProperties.CONTENT_TYPE_JSON)
				.setContentEncoding(StandardCharsets.UTF_8.name())
				.setMessageId("outbox-" + event.getId())
				.setType(event.getEventType())
				.setHeader(ORG_HEADER, event.getOrgId())
				.setTimestamp(Date.from(event.getCreatedAt()))
				.build();
	}
}
