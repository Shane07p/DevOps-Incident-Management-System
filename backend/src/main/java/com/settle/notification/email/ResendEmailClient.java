package com.settle.notification.email;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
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
	private final Duration deadline;

	public ResendEmailClient(
			JsonMapper json,
			@Value("${app.email.api-key}") String apiKey,
			@Value("${app.email.from}") String from,
			@Value("${app.email.endpoint:https://api.resend.com/emails}") URI endpoint,
			@Value("${app.email.deadline:5s}") Duration deadline) {
		this.json = json;
		this.apiKey = apiKey.strip();
		this.from = from.strip();
		this.endpoint = endpoint;
		this.deadline = deadline;
	}

	boolean isEnabled() {
		return !apiKey.isEmpty();
	}

	/**
	 * One call to Resend, ended at the deadline wherever it is: Java's own request timeout stops counting once the
	 * headers arrive, so a body that then stalls would otherwise hold the only email consumer (review of #315).
	 */
	void send(String messageId, String address, String subject, String text, String html) {
		String body = json.writeValueAsString(Map.of(
				"from", from, "to", List.of(address), "subject", subject, "text", text, "html", html));
		CompletableFuture<HttpResponse<Void>> call;
		try {
			HttpRequest request = HttpRequest.newBuilder(endpoint)
					.timeout(deadline)
					.header("Authorization", "Bearer " + apiKey)
					// Protect redelivery if Resend accepted the send before the delivery record committed.
					.header("Idempotency-Key", "settle-email/" + messageId)
					.header("Content-Type", "application/json")
					.POST(HttpRequest.BodyPublishers.ofString(body))
					.build();
			call = http.sendAsync(request, HttpResponse.BodyHandlers.discarding());
		}
		catch (IllegalArgumentException e) {
			// Invalid header diagnostics may contain the key.
			throw new SendFailed("Resend request failed");
		}
		int status;
		try {
			status = call.get(deadline.toMillis(), TimeUnit.MILLISECONDS).statusCode();
		}
		catch (TimeoutException e) {
			call.cancel(true);
			throw new SendFailed("Resend did not answer within " + deadline.toSeconds() + " s");
		}
		catch (ExecutionException e) {
			// Transport errors may contain private details.
			throw new SendFailed("Resend request failed");
		}
		catch (InterruptedException e) {
			call.cancel(true);
			Thread.currentThread().interrupt();
			throw new SendFailed("Resend request interrupted");
		}
		if (status < 200 || status >= 300) {
			throw new SendFailed("Resend answered HTTP " + status);
		}
	}

	static final class SendFailed extends RuntimeException {
		SendFailed(String message) {
			super(message);
		}
	}
}
