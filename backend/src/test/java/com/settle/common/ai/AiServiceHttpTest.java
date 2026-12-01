package com.settle.common.ai;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.json.JsonMapper;

/** The one place the ai-service base URL is read and checked; each client's own failure policy is tested with it. */
class AiServiceHttpTest {

	private final AtomicReference<String> requestPath = new AtomicReference<>();

	private final AtomicReference<String> requestBody = new AtomicReference<>();

	private HttpServer server;

	private String baseUrl;

	@BeforeEach
	void startStub() throws IOException {
		server = HttpServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
		server.createContext("/", exchange -> {
			requestPath.set(exchange.getRequestURI().getPath());
			requestBody.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
			byte[] answer = "{\"echo\":\"ok\"}".getBytes(StandardCharsets.UTF_8);
			exchange.sendResponseHeaders(200, answer.length);
			try (var output = exchange.getResponseBody()) {
				output.write(answer);
			}
		});
		server.start();
		baseUrl = "http://127.0.0.1:" + server.getAddress().getPort();
	}

	@AfterEach
	void stopStub() {
		server.stop(0);
	}

	@ParameterizedTest
	@NullAndEmptySource
	@ValueSource(strings = "   ")
	@DisplayName("No service URL turns every AI feature off")
	void noUrlTurnsAiOff(String url) {
		assertThat(http(url).isEnabled()).isFalse();
	}

	@ParameterizedTest
	@ValueSource(strings = {
			"ftp://127.0.0.1",
			"http:/no-host",
			"http://user:secret@127.0.0.1",
			"http://127.0.0.1?key=1",
			"http://127.0.0.1#part"
	})
	@DisplayName("A URL that is not a plain HTTP(S) base URL is refused at startup, without echoing it")
	void refusesAUrlThatIsNotAPlainHttpBaseUrl(String url) {
		assertThatThrownBy(() -> http(url))
				.isInstanceOf(IllegalArgumentException.class)
				.hasMessage("AI service URL must be an HTTP(S) base URL without credentials or query parameters");
	}

	@Test
	@DisplayName("A path is posted as JSON under the base URL, with or without its trailing slash and spaces")
	void postsJsonUnderTheBasePath() throws AiServiceException {
		Echo answer = http(" " + baseUrl + "/ai ").post("draft", Map.of("kind", "SUMMARY"), Echo.class, Duration.ofSeconds(2));

		assertThat(answer).isEqualTo(new Echo("ok"));
		assertThat(requestPath.get()).isEqualTo("/ai/draft");
		assertThat(requestBody.get()).isEqualTo("{\"kind\":\"SUMMARY\"}");
		assertThat(http("https://ai.example.test/").isEnabled()).isTrue();
	}

	@ParameterizedTest
	@ValueSource(longs = {0, -1})
	@DisplayName("A deadline that is not positive is refused at startup")
	void refusesADeadlineThatIsNotPositive(long seconds) {
		assertThatThrownBy(() -> AiServiceHttp.positive(Duration.ofSeconds(seconds), "AI draft timeout"))
				.isInstanceOf(IllegalArgumentException.class)
				.hasMessage("AI draft timeout must be positive");
	}

	private static AiServiceHttp http(String url) {
		return new AiServiceHttp(url, JsonMapper.builder().build());
	}

	private record Echo(String echo) {
	}
}
