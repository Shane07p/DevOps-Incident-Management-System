package com.settle.incident.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.settle.catalog.entity.ServiceEntity;
import com.settle.catalog.entity.Severity;
import com.settle.catalog.repository.ServiceRepository;
import com.settle.common.ai.AiServiceHttp;
import com.settle.incident.dto.TriageHintRequest;
import com.settle.incident.dto.TriageHintResponse;
import com.settle.incident.dto.TriageHintServiceDto;
import com.settle.incident.dto.TriageSimilarIncidentDto;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.json.JsonMapper;

class TriageHintServiceTest {

	private final AtomicInteger status = new AtomicInteger(200);

	private final AtomicInteger delayMillis = new AtomicInteger();

	private final AtomicReference<String> requestBody = new AtomicReference<>();

	private final AtomicReference<String> responseBody = new AtomicReference<>(
			"{\"aiGenerated\":true,\"severity\":\"SEV2\",\"service\":{\"id\":1,\"name\":\"Payments\"},\"reason\":\"High urgency\"}"
	);

	private final IncidentSimilarityService similarity = mock(IncidentSimilarityService.class);

	private final ServiceRepository services = mock(ServiceRepository.class);

	private HttpServer server;

	private String baseUrl;

	@BeforeEach
	void startStub() throws IOException {
		server = HttpServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
		server.createContext("/triage", this::respond);
		server.start();
		baseUrl = "http://127.0.0.1:" + server.getAddress().getPort();
	}

	@AfterEach
	void stopStub() {
		server.stop(0);
	}

	@Test
	@DisplayName("Returns empty optional when service URL is not configured")
	void returnsEmptyWhenDisabled() {
		assertThat(service("").hint(new TriageHintRequest("Title", "Desc"))).isEmpty();
		verifyNoInteractions(similarity, services);
	}

	@Test
	@DisplayName("Sends the incident's similar past incidents and the org's services, and keeps a suggested org service")
	void hintSendsSimilarIncidentsAndOrgServices() {
		ServiceEntity payments = mock(ServiceEntity.class);
		when(payments.getId()).thenReturn(1L);
		when(payments.getName()).thenReturn("Payments");
		when(services.findAllByOrderByNameAsc()).thenReturn(List.of(payments));
		when(similarity.findSimilarForTriage("Payment timeout", "504 errors"))
				.thenReturn(List.of(new TriageSimilarIncidentDto(4L, "Checkout 504s", "SEV2", new TriageHintServiceDto(1L, "Payments"))));

		var result = service(baseUrl).hint(new TriageHintRequest("Payment timeout", "504 errors"));

		assertThat(result).hasValueSatisfying(hint -> assertThat(hint.service()).isEqualTo(new TriageHintServiceDto(1L, "Payments")));
		assertThat(requestBody.get()).contains("\"similar_incidents\":[{", "Checkout 504s", "\"services\":[{\"id\":1,\"name\":\"Payments\"}]");
	}

	@Test
	@DisplayName("Successfully parses valid triage hint response with Severity enum and valid service")
	void parsesValidResponse() {
		var service = service(baseUrl);

		var orgServices = List.of(new TriageHintServiceDto(1L, "Payments"));
		var result = service.fetchHint(new TriageHintRequest("Payment timeout", "504 errors on checkout"), List.of(), orgServices);

		assertThat(result).isPresent();
		TriageHintResponse hint = result.orElseThrow();
		assertThat(hint.severity()).isEqualTo(Severity.SEV2);
		assertThat(hint.service()).isNotNull();
		assertThat(hint.service().id()).isEqualTo(1L);
		assertThat(hint.service().name()).isEqualTo("Payments");
		assertThat(hint.reason()).isEqualTo("High urgency");
		assertThat(requestBody.get()).contains("\"title\":\"Payment timeout\"", "\"description\":\"504 errors on checkout\"");
	}

	@Test
	@DisplayName("Sets suggested service to null when suggested service ID is not in org services (Point 2)")
	void rejectsForeignServiceSuggestion() {
		var service = service(baseUrl);
		// AI response suggests service id 1, but org only has service id 99
		var orgServices = List.of(new TriageHintServiceDto(99L, "OtherService"));
		var result = service.fetchHint(new TriageHintRequest("Payment timeout", "504 errors"), List.of(), orgServices);

		assertThat(result).isPresent();
		assertThat(result.orElseThrow().severity()).isEqualTo(Severity.SEV2);
		assertThat(result.orElseThrow().service()).isNull();
	}

	@Test
	@DisplayName("Returns empty optional when AI returns an invalid severity string (Point 4)")
	void returnsEmptyOnInvalidSeverityString() {
		responseBody.set("{\"aiGenerated\":true,\"severity\":\"INVALID_SEV\",\"service\":null,\"reason\":\"Bad severity\"}");
		var service = service(baseUrl);

		var result = service.fetchHint(new TriageHintRequest("Some incident", "Some detail"), List.of(), List.of());

		assertThat(result).isEmpty();
	}

	@Test
	@DisplayName("Handles null service in AI response")
	void handlesNullService() {
		responseBody.set("{\"aiGenerated\":true,\"severity\":\"SEV3\",\"service\":null,\"reason\":\"Moderate impact\"}");
		var service = service(baseUrl);

		var result = service.fetchHint(new TriageHintRequest("Minor issue", "Some detail"), List.of(), List.of());

		assertThat(result).isPresent();
		assertThat(result.orElseThrow().severity()).isEqualTo(Severity.SEV3);
		assertThat(result.orElseThrow().service()).isNull();
	}

	@Test
	@DisplayName("Returns empty optional on HTTP error status")
	void returnsEmptyOnHttpError() {
		status.set(503);
		var service = service(baseUrl);

		var result = service.fetchHint(new TriageHintRequest("Title", "Desc"), List.of(), List.of());

		assertThat(result).isEmpty();
	}

	@Test
	@DisplayName("Returns empty optional on unreadable response")
	void returnsEmptyOnMalformedJson() {
		responseBody.set("not-json");
		var service = service(baseUrl);

		var result = service.fetchHint(new TriageHintRequest("Title", "Desc"), List.of(), List.of());

		assertThat(result).isEmpty();
	}

	@Test
	@DisplayName("Returns empty optional on timeout")
	void returnsEmptyOnTimeout() {
		delayMillis.set(300);
		var service = service(baseUrl, Duration.ofMillis(50));

		var result = service.fetchHint(new TriageHintRequest("Title", "Desc"), List.of(), List.of());

		assertThat(result).isEmpty();
	}

	@ParameterizedTest
	@ValueSource(strings = {
			"null",
			"{\"aiGenerated\":true,\"severity\":null,\"service\":null,\"reason\":\"No severity\"}",
			"{\"aiGenerated\":true,\"severity\":\"SEV2\",\"service\":null,\"reason\":null}"
	})
	@DisplayName("Returns empty optional when the answer has no severity or no reason")
	void returnsEmptyWithoutSeverityOrReason(String body) {
		responseBody.set(body);

		assertThat(service(baseUrl).fetchHint(new TriageHintRequest("Title", "Desc"), List.of(), List.of())).isEmpty();
	}

	@Test
	@DisplayName("Reads a severity in any case and with spaces around it")
	void readsSeverityInAnyCase() {
		responseBody.set("{\"aiGenerated\":true,\"severity\":\" sev1 \",\"service\":null,\"reason\":\"Checkout is down\"}");

		assertThat(service(baseUrl).fetchHint(new TriageHintRequest("Checkout down", "Desc"), List.of(), List.of()))
				.hasValueSatisfying(hint -> assertThat(hint.severity()).isEqualTo(Severity.SEV1));
	}

	@ParameterizedTest
	@ValueSource(strings = {"{\"id\":null,\"name\":\"Payments\"}", "{\"id\":1,\"name\":null}"})
	@DisplayName("Drops a suggested service that has no id or no name, and keeps the severity")
	void dropsIncompleteServiceSuggestion(String suggested) {
		responseBody.set("{\"aiGenerated\":true,\"severity\":\"SEV2\",\"service\":" + suggested + ",\"reason\":\"High urgency\"}");

		var result = service(baseUrl).fetchHint(new TriageHintRequest("Title", "Desc"), List.of(),
				List.of(new TriageHintServiceDto(1L, "Payments")));

		assertThat(result).hasValueSatisfying(hint -> {
			assertThat(hint.severity()).isEqualTo(Severity.SEV2);
			assertThat(hint.service()).isNull();
		});
	}

	@Test
	@DisplayName("Returns empty optional when the AI service refuses the connection")
	void returnsEmptyOnRefusedConnection() throws IOException {
		int closedPort;
		try (ServerSocket socket = new ServerSocket(0, 0, InetAddress.getByName("127.0.0.1"))) {
			closedPort = socket.getLocalPort();
		}

		assertThat(service("http://127.0.0.1:" + closedPort).fetchHint(new TriageHintRequest("Title", "Desc"), List.of(), List.of()))
				.isEmpty();
	}

	@Test
	@DisplayName("An interrupted request gives up and keeps the interrupt")
	void interruptedRequestKeepsTheInterrupt() {
		delayMillis.set(1000);
		var service = service(baseUrl, Duration.ofSeconds(5));
		Thread.currentThread().interrupt();
		try {
			assertThat(service.fetchHint(new TriageHintRequest("Title", "Desc"), List.of(), List.of())).isEmpty();
			assertThat(Thread.currentThread().isInterrupted()).isTrue();
		}
		finally {
			Thread.interrupted();
		}
	}

	@ParameterizedTest
	@ValueSource(longs = {0, -1})
	@DisplayName("A timeout that is not positive is refused at startup")
	void refusesATimeoutThatIsNotPositive(long seconds) {
		assertThatThrownBy(() -> service(baseUrl, Duration.ofSeconds(seconds)))
				.isInstanceOf(IllegalArgumentException.class);
	}

	private TriageHintService service(String url) {
		return service(url, Duration.ofSeconds(2));
	}

	private TriageHintService service(String url, Duration timeout) {
		return new TriageHintService(new AiServiceHttp(url, "", null, JsonMapper.builder().build()), timeout, similarity, services);
	}

	private void respond(HttpExchange exchange) throws IOException {
		requestBody.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
		int sleep = delayMillis.get();
		if (sleep > 0) {
			try {
				Thread.sleep(sleep);
			} catch (InterruptedException e) {
				Thread.currentThread().interrupt();
			}
		}
		byte[] bytes = responseBody.get().getBytes(StandardCharsets.UTF_8);
		exchange.getResponseHeaders().set("Content-Type", "application/json");
		exchange.sendResponseHeaders(status.get(), bytes.length);
		exchange.getResponseBody().write(bytes);
		exchange.close();
	}
}
