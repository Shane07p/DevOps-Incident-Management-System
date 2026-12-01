package com.settle.notification.email;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
public class ResendEmailClient {

	private final HttpClient http = HttpClient.newBuilder()
			.connectTimeout(Duration.ofSeconds(3))
			.followRedirects(HttpClient.Redirect.NEVER)
			.build();
	private final JsonMapper json;
	private final String apiKey;
	private final String from;
	private final URI endpoint;

	public ResendEmailClient(
			JsonMapper json,
			@Value("${app.email.api-key}") String apiKey,
			@Value("${app.email.from}") String from,
			@Value("${app.email.endpoint:https://api.resend.com/emails}") URI endpoint) {
		this.json = json;
		this.apiKey = apiKey.strip();
		this.from = from.strip();
		this.endpoint = endpoint;
	}

	boolean isEnabled() {
		return !apiKey.isEmpty();
	}

	void send(String messageId, String address, String subject, String text, String html) {
		String body = json.writeValueAsString(Map.of(
				"from", from, "to", List.of(address), "subject", subject, "text", text, "html", html));
		try {
			HttpRequest request = HttpRequest.newBuilder(endpoint)
					.timeout(Duration.ofSeconds(5))
					.header("Authorization", "Bearer " + apiKey)
					// Protect redelivery if Resend accepted the send before the delivery record committed.
					.header("Idempotency-Key", "settle-email/" + messageId)
					.header("Content-Type", "application/json")
					.POST(HttpRequest.BodyPublishers.ofString(body))
					.build();
			int status = http.send(request, HttpResponse.BodyHandlers.discarding()).statusCode();
			if (status < 200 || status >= 300) {
				throw new SendFailed("Resend answered HTTP " + status);
			}
		}
		catch (IOException | IllegalArgumentException e) {
			// Transport errors and invalid header diagnostics may contain private details.
			throw new SendFailed("Resend request failed");
		}
		catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			throw new SendFailed("Resend request interrupted");
		}
	}

	static final class SendFailed extends RuntimeException {
		SendFailed(String message) {
			super(message);
		}
	}
}
