package com.settle.incident.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;

import com.settle.common.config.MessagingConfig;
import com.settle.incident.entity.Outbox;
import com.settle.incident.entity.OutboxStatus;
import com.settle.incident.repository.OutboxRepository;
import com.settle.notification.dto.NotificationCreated;
import com.settle.support.IntegrationTest;
import java.net.ConnectException;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.AmqpConnectException;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

/** The outbox relay against a real RabbitMQ (#82): publish and consume, order, and an unconfirmed send. */
@IntegrationTest
@Testcontainers
class OutboxRelayTest {

	@Container
	static final RabbitMQContainer RABBIT = new RabbitMQContainer(DockerImageName.parse("rabbitmq:4.4.0"));

	@DynamicPropertySource
	static void rabbit(DynamicPropertyRegistry registry) {
		registry.add("spring.rabbitmq.addresses", RABBIT::getAmqpUrl);
		// The tests run each pass by hand; the scheduler waits an hour.
		registry.add("app.outbox.relay-delay-ms", () -> "3600000");
		registry.add("spring.rabbitmq.listener.simple.auto-startup", () -> "false");
	}

	@Autowired
	private OutboxRelay relay;

	@Autowired
	private OutboxRepository outbox;

	@Autowired
	private AmqpAdmin admin;

	@Autowired
	private Clock clock;

	@MockitoSpyBean
	private RabbitTemplate rabbitTemplate;

	private Binding binding;

	@BeforeEach
	void bindEmailQueue() {
		TopicExchange exchange = new TopicExchange(MessagingConfig.EVENTS_EXCHANGE, true, false);
		Queue email = new Queue(MessagingConfig.EMAIL_QUEUE);
		binding = BindingBuilder.bind(email).to(exchange).with("notification.created");
		admin.declareBinding(binding);
	}

	@Test
	void aPendingEventIsPublishedConsumedAndMarkedSent() {
		Outbox retired = outbox.saveAndFlush(new Outbox("INCIDENT", 7L, "INCIDENT_ESCALATED",
				"{}", clock.instant().minusSeconds(90)));
		Outbox event = outbox.saveAndFlush(new Outbox("NOTIFICATION", 7L, NotificationCreated.EVENT_TYPE, "{\"incidentId\":7}", clock.instant()));

		assertThat(relay.relayOnce()).isEqualTo(1);

		Message received = rabbitTemplate.receive(MessagingConfig.EMAIL_QUEUE, 5_000);
		assertThat(received).isNotNull();
		assertThat(new String(received.getBody(), StandardCharsets.UTF_8)).isEqualTo("{\"incidentId\":7}");
		assertThat(received.getMessageProperties().getReceivedRoutingKey()).isEqualTo("notification.created");
		assertThat(received.getMessageProperties().getMessageId()).isEqualTo("outbox-" + event.getId());
		assertThat(received.getMessageProperties().getContentType()).isEqualTo("application/json");
		// Consumers learn the event's org from the message (D48).
		assertThat(((Number) received.getMessageProperties().getHeader(OutboxRelay.ORG_HEADER)).longValue()).isEqualTo(event.getOrgId());

		Outbox after = outbox.findById(event.getId()).orElseThrow();
		assertThat(after.getStatus()).isEqualTo(OutboxStatus.SENT);
		assertThat(after.getProcessedAt()).isNotNull();
		assertThat(outbox.findById(retired.getId()).orElseThrow().getStatus()).isEqualTo(OutboxStatus.PENDING);
	}

	@Test
	void eventsLeaveOldestFirst() {
		Outbox older = outbox.saveAndFlush(new Outbox("NOTIFICATION", 1L, NotificationCreated.EVENT_TYPE, "{\"n\":1}", clock.instant().minusSeconds(60)));
		Outbox newer = outbox.saveAndFlush(new Outbox("NOTIFICATION", 2L, NotificationCreated.EVENT_TYPE, "{\"n\":2}", clock.instant()));

		assertThat(relay.relayOnce()).isEqualTo(2);

		assertThat(rabbitTemplate.receive(MessagingConfig.EMAIL_QUEUE, 5_000).getMessageProperties().getMessageId()).isEqualTo("outbox-" + older.getId());
		assertThat(rabbitTemplate.receive(MessagingConfig.EMAIL_QUEUE, 5_000).getMessageProperties().getMessageId()).isEqualTo("outbox-" + newer.getId());
	}

	@Test
	void anEventTheBrokerDoesNotConfirmStaysPending() {
		Outbox event = outbox.saveAndFlush(new Outbox("NOTIFICATION", 9L, NotificationCreated.EVENT_TYPE, "{\"incidentId\":9}", clock.instant()));
		doThrow(new AmqpConnectException(new ConnectException("RabbitMQ is down")))
				.when(rabbitTemplate).send(anyString(), anyString(), any(Message.class), any(CorrelationData.class));

		assertThat(relay.relayOnce()).isZero();

		Outbox after = outbox.findById(event.getId()).orElseThrow();
		assertThat(after.getStatus()).isEqualTo(OutboxStatus.PENDING);
		assertThat(after.getProcessedAt()).isNull();
	}

	@Test
	void anEventNoQueueTakesStaysPending() {
		// The exchange is there, but no consumer has bound a queue: RabbitMQ confirms, then drops it.
		admin.removeBinding(binding);
		Outbox event = outbox.saveAndFlush(new Outbox("NOTIFICATION", 9L, NotificationCreated.EVENT_TYPE, "{\"incidentId\":9}", clock.instant()));

		assertThat(relay.relayOnce()).isZero();

		Outbox after = outbox.findById(event.getId()).orElseThrow();
		assertThat(after.getStatus()).isEqualTo(OutboxStatus.PENDING);
		assertThat(after.getProcessedAt()).isNull();
	}
}
