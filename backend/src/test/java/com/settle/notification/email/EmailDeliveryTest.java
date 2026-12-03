package com.settle.notification.email;

import static com.settle.common.config.MessagingConfig.EMAIL_FAILED_QUEUE;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.settle.catalog.entity.Severity;
import com.settle.common.config.MessagingConfig;
import com.settle.common.tenancy.OrgContext;
import com.settle.incident.entity.Outbox;
import com.settle.incident.entity.OutboxStatus;
import com.settle.incident.repository.IncidentRepository;
import com.settle.incident.repository.OutboxRepository;
import com.settle.incident.service.OutboxRelay;
import com.settle.notification.dto.NotificationCreated;
import com.settle.notification.entity.EmailDelivery;
import com.settle.notification.entity.EmailDelivery.Status;
import com.settle.notification.entity.NotificationKind;
import com.settle.notification.repository.EmailDeliveryRepository;
import com.settle.notification.repository.NotificationRepository;
import com.settle.notification.service.NotificationService;
import com.settle.org.service.OrgMembers;
import com.settle.support.IntegrationTest;
import com.settle.support.TestOrgs;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistrar;
import org.springframework.test.context.TestPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@TestPropertySource(properties = "app.email.api-key=synthetic-resend-test-key")
@ExtendWith(OutputCaptureExtension.class)
class EmailDeliveryTest extends EmailDeliveryFixture {

	@Test
	@DisplayName("TC-FR-07.2a: A committed notification goes through the relay, queue, worker and HTTP provider")
	void sendsOneEmailToTheBellRecipient() {
		Outbox event = queueNotification("Check checkout <first>");
		assertThat(event.getEventType()).isEqualTo(NotificationCreated.EVENT_TYPE);
		assertThat(event.getPayload()).doesNotContain(ADDRESS, KEY);
		var payload = json.readValue(event.getPayload(), NotificationCreated.class);
		assertThat(payload.kind()).isEqualTo(NotificationKind.PAGE);
		assertThat(payload.recipientUserId()).isEqualTo(org.adminId());
		assertThat(payload.orgId()).isEqualTo(org.orgId());
		assertThat(payload.incidentId()).isEqualTo(incidentId);
		assertThat(payload.severity()).isEqualTo(Severity.SEV2);

		assertThat(relay.relayOnce()).isEqualTo(1);
		EmailDelivery delivery = awaitDelivery(event, Status.SENT);
		assertThat(delivery.getSentAt()).isNotNull();
		assertThat(delivery.getNotificationId()).isEqualTo(event.getAggregateId());
		assertThat(OrgContext.runAs(org.orgId(), () -> outbox.findById(event.getId()).orElseThrow().getStatus()))
				.isEqualTo(OutboxStatus.SENT);
		assertThat(stub.requests).singleElement().satisfies(request -> {
			assertThat(request.method()).isEqualTo("POST");
			assertThat(request.path()).isEqualTo("/emails");
			assertThat(request.authorization()).isEqualTo("Bearer " + KEY);
			assertThat(request.idempotencyKey()).isEqualTo("settle-email/" + messageId(event));
			JsonNode body = json.readTree(request.body());
			assertThat(body.path("from").asString()).isEqualTo("Settle <alerts@example.test>");
			assertThat(body.path("to").get(0).asString()).isEqualTo(ADDRESS);
			assertThat(body.path("subject").asString()).isEqualTo("[Settle] INC-1 Checkout unavailable");
			assertThat(body.path("text").asString()).contains("Check checkout <first>", "SEV2", link());
			assertThat(body.path("html").asString()).contains("Check checkout &lt;first&gt;", "SEV2", link())
					.doesNotContain("<first>");
		});
	}

	@Test
	@DisplayName("TC-FR-07.2b/f: Three failing sends go to the failed queue without leaking provider secrets")
	void exhaustsRetriesAndRecordsFailure(CapturedOutput output) {
		stub.status.set(500);
		Outbox event = queueNotification("Investigate failures");
		assertThat(relay.relayOnce()).isEqualTo(1);

		Message deadLetter = rabbit.receive(EMAIL_FAILED_QUEUE, 15_000);
		assertThat(deadLetter).isNotNull();
		assertThat(deadLetter.getMessageProperties().getMessageId()).isEqualTo(messageId(event));
		assertThat(awaitDelivery(event, Status.FAILED).getSentAt()).isNull();
		assertThat(stub.requests).hasSize(3).allSatisfy(request ->
				assertThat(request.idempotencyKey()).isEqualTo("settle-email/" + messageId(event)));
		assertThat(output.getAll()).contains("Resend answered HTTP 500").doesNotContain(KEY, ADDRESS);

		stub.status.set(200);
		rabbit.send(MessagingConfig.EVENTS_EXCHANGE, "notification.created", MessageBuilder
				.withBody(event.getPayload().getBytes(StandardCharsets.UTF_8))
				.setMessageId(messageId(event)).setHeader(OutboxRelay.ORG_HEADER, org.orgId()).build());

		Message repeated = rabbit.receive(EMAIL_FAILED_QUEUE, 15_000);
		assertThat(repeated).isNotNull();
		assertThat(repeated.getMessageProperties().getMessageId()).isEqualTo(messageId(event));
		assertThat(awaitDelivery(event, Status.FAILED).getSentAt()).isNull();
		assertThat(stub.requests).hasSize(3);
	}

	@Test
	@DisplayName("TC-FR-07.2c: A repeated delivery with the same message id sends only once")
	void duplicateMessageDoesNotSendAgain() {
		Outbox first = queueNotification("First delivery");
		assertThat(relay.relayOnce()).isEqualTo(1);
		awaitDelivery(first, Status.SENT);
		rabbit.send(MessagingConfig.EVENTS_EXCHANGE, "notification.created", MessageBuilder
				.withBody(first.getPayload().getBytes(StandardCharsets.UTF_8))
				.setMessageId(messageId(first)).setHeader(OutboxRelay.ORG_HEADER, org.orgId()).build());

		// The next message is a barrier: the single consumer must process the duplicate before it.
		Outbox next = queueNotification("Next delivery");
		assertThat(relay.relayOnce()).isEqualTo(1);
		awaitDelivery(next, Status.SENT);
		assertThat(stub.requests).extracting(ResendStub.Request::idempotencyKey)
				.containsExactly("settle-email/" + messageId(first), "settle-email/" + messageId(next));
		assertThat(rabbit.receive(EMAIL_FAILED_QUEUE)).isNull();
	}

	@Test
	@DisplayName("TC-FR-07.2e: Rolling back a notification also rolls back its email event")
	void rollbackDiscardsTheNotificationAndOutboxEvent() {
		Outbox rolledBack = OrgContext.runAs(org.orgId(), () -> new TransactionTemplate(manager).execute(tx -> {
			Outbox event = persistNotification("Rolled back");
			tx.setRollbackOnly();
			return event;
		}));
		assertThat(rolledBack).isNotNull();
		OrgContext.runAs(org.orgId(), () -> {
			assertThat(outbox.findById(rolledBack.getId())).isEmpty();
			assertThat(notifications.findById(rolledBack.getAggregateId())).isEmpty();
			return null;
		});
		assertThat(relay.relayOnce()).isZero();
		assertThat(stub.requests).isEmpty();
	}
}

@TestPropertySource(properties = "app.email.api-key=")
class EmailDisabledTest extends EmailDeliveryFixture {

	@Test
	@DisplayName("TC-FR-07.2d: Without a Resend key the worker acknowledges and skips the email")
	void blankKeyConsumesWithoutAnHttpCall() {
		Outbox event = queueNotification("Bell only");
		assertThat(relay.relayOnce()).isEqualTo(1);
		assertThat(awaitDelivery(event, Status.SKIPPED).getSentAt()).isNull();
		Outbox next = queueNotification("Still bell only");
		assertThat(relay.relayOnce()).isEqualTo(1);
		awaitDelivery(next, Status.SKIPPED);
		assertThat(stub.requests).isEmpty();
		assertThat(rabbit.receive(EMAIL_FAILED_QUEUE)).isNull();
	}
}

// Sign-up is open and addresses are never verified, so email goes only to orgs on the allowlist (review of #315).
@TestPropertySource(properties = {"app.email.api-key=synthetic-resend-test-key", "app.email.allowed-orgs=some-other-org"})
class EmailNotAllowedTest extends EmailDeliveryFixture {

	@Test
	@DisplayName("TC-FR-07.2g: An org that isn't on the allowlist gets no email; the bell still works")
	void anOrgOffTheAllowlistIsSkippedWithoutAnHttpCall() {
		Outbox event = queueNotification("Bell only for this org");
		assertThat(relay.relayOnce()).isEqualTo(1);

		assertThat(awaitDelivery(event, Status.SKIPPED).getSentAt()).isNull();
		assertThat(stub.requests).isEmpty();
	}
}

@IntegrationTest
@Import(EmailDeliveryFixture.Settings.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
@TestPropertySource(properties = {
		// The listener condition needs a nonblank address. ServiceConnection supplies the actual test broker.
		"spring.rabbitmq.addresses=localhost",
		"app.email.from=Settle <alerts@example.test>",
		"app.email.public-url=https://settle.example.test/",
		"app.email.allowed-orgs=*",
		"app.outbox.relay-delay-ms=3600000",
		"spring.rabbitmq.listener.simple.retry.initial-interval=25ms"
})
abstract class EmailDeliveryFixture {

	static final String ADDRESS = "bell-recipient@example.test";
	static final String KEY = "synthetic-resend-test-key";

	@Autowired TestOrgs orgs;
	@Autowired OrgMembers members;
	@Autowired IncidentRepository incidents;
	@Autowired NotificationService service;
	@Autowired NotificationRepository notifications;
	@Autowired OutboxRepository outbox;
	@Autowired OutboxRelay relay;
	@Autowired EmailDeliveryRepository deliveries;
	@Autowired PlatformTransactionManager manager;
	@Autowired RabbitTemplate rabbit;
	@Autowired JsonMapper json;
	@Autowired ResendStub stub;

	TestOrgs.SignedUp org;
	long incidentId;

	@BeforeEach
	void setUp() throws Exception {
		stub.status.set(202);
		stub.requests.clear();
		org = orgs.signUp(ADDRESS, "Email tests");
		long serviceId = orgs.createService(org.adminToken(), "Checkout", org.adminId());
		incidentId = TestOrgs.id(orgs.declareIncident(org.adminToken(), serviceId, "Checkout unavailable"));
	}

	@AfterEach
	void cleanUp() {
		if (org != null) {
			orgs.delete(org.orgId());
		}
	}

	Outbox queueNotification(String message) {
		return OrgContext.runAs(org.orgId(),
				() -> new TransactionTemplate(manager).execute(tx -> persistNotification(message)));
	}

	Outbox persistNotification(String message) {
		var recipient = members.find(org.adminId()).orElseThrow().getUser();
		var incident = incidents.findById(incidentId).orElseThrow();
		var notification = service.createNotification(recipient, incident, NotificationKind.PAGE, message);
		return outbox.findByAggregateTypeAndAggregateIdOrderByCreatedAtAsc("NOTIFICATION", notification.getId()).getFirst();
	}

	EmailDelivery awaitDelivery(Outbox event, Status status) {
		return await().atMost(Duration.ofSeconds(15)).until(
				() -> OrgContext.runAs(org.orgId(), () -> deliveries.findByMessageId(messageId(event)).orElse(null)),
				delivery -> delivery != null && delivery.getStatus() == status);
	}

	String link() {
		return "https://settle.example.test/incidents/" + incidentId;
	}

	static String messageId(Outbox event) {
		return "outbox-" + event.getId();
	}

	@TestConfiguration(proxyBeanMethods = false)
	static class Settings {

		@Bean
		@ServiceConnection
		RabbitMQContainer rabbit() {
			return new RabbitMQContainer(DockerImageName.parse("rabbitmq:4.4.0"));
		}

		@Bean(destroyMethod = "close")
		ResendStub resendStub() throws IOException {
			return new ResendStub();
		}

		@Bean
		DynamicPropertyRegistrar resendEndpoint(ResendStub stub) {
			return registry -> registry.add("app.email.endpoint", () -> stub.endpoint().toString());
		}
	}

	static final class ResendStub implements AutoCloseable {
		record Request(String method, String path, String authorization, String idempotencyKey, String body) {}

		final AtomicInteger status = new AtomicInteger(202);
		final List<Request> requests = new CopyOnWriteArrayList<>();
		private final HttpServer server;

		ResendStub() throws IOException {
			server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
			server.createContext("/", exchange -> {
				try (exchange) {
					requests.add(new Request(exchange.getRequestMethod(), exchange.getRequestURI().getPath(),
							exchange.getRequestHeaders().getFirst("Authorization"),
							exchange.getRequestHeaders().getFirst("Idempotency-Key"),
							new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8)));
					byte[] body = ("Provider diagnostic: " + KEY + " " + ADDRESS).getBytes(StandardCharsets.UTF_8);
					exchange.sendResponseHeaders(status.get(), body.length);
					exchange.getResponseBody().write(body);
				}
			});
			server.start();
		}

		URI endpoint() {
			return URI.create("http://127.0.0.1:" + server.getAddress().getPort() + "/emails");
		}

		@Override
		public void close() {
			server.stop(0);
		}
	}
}
