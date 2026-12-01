package com.settle.common.config;

import com.settle.incident.service.OutboxRelay;
import com.settle.notification.dto.NotificationCreated;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** The outbox exchange and email queues (D24, D47), declared on the first broker connection. */
@Configuration(proxyBeanMethods = false)
public class MessagingConfig {

	public static final String EVENTS_EXCHANGE = "settle.events";
	public static final String EMAIL_QUEUE = "settle.email";
	public static final String EMAIL_FAILED_QUEUE = "settle.email.failed";

	private static final String EMAIL_DEAD_LETTER_EXCHANGE = "settle.email.dead";

	@Bean
	TopicExchange eventsExchange() {
		return new TopicExchange(EVENTS_EXCHANGE, true, false);
	}

	@Bean
	Declarables emailQueues(TopicExchange eventsExchange) {
		// Serialize email deliveries across instances, including overlapping deployments.
		Queue email = QueueBuilder.durable(EMAIL_QUEUE).singleActiveConsumer()
				.deadLetterExchange(EMAIL_DEAD_LETTER_EXCHANGE).deadLetterRoutingKey(EMAIL_FAILED_QUEUE).build();
		DirectExchange deadLetter = new DirectExchange(EMAIL_DEAD_LETTER_EXCHANGE);
		Queue failed = QueueBuilder.durable(EMAIL_FAILED_QUEUE).build();
		return new Declarables(email, deadLetter, failed,
				BindingBuilder.bind(email).to(eventsExchange).with(OutboxRelay.routingKey(NotificationCreated.EVENT_TYPE)),
				BindingBuilder.bind(failed).to(deadLetter).with(EMAIL_FAILED_QUEUE));
	}
}
