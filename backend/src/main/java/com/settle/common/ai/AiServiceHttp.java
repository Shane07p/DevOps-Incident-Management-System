package com.settle.common.ai;

import com.settle.common.tenancy.OrgContext;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.Set;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

/**
 * The HTTP transport every ai-service client shares (triage, embedding, investigation, drafting). It holds the
 * service's base URL, refused at startup when it carries credentials, a query or a fragment, and posts JSON with
 * a deadline per call. Redirects are never followed. What a failure means, an empty answer or a 503, stays with
 * each client.
 */
@Component
@Slf4j
public class AiServiceHttp {

	private static final Duration CONNECT_TIMEOUT = Duration.ofSeconds(2);
	private static final Set<String> CHAT_PATHS = Set.of("investigate", "draft");

	private final URI base;
	private final String serviceToken;
	private final Long demoOrgId;

	private final JsonMapper jsonMapper;

	private final HttpClient httpClient = HttpClient.newBuilder()
			.connectTimeout(CONNECT_TIMEOUT)
			.followRedirects(HttpClient.Redirect.NEVER)
			.build();

	public AiServiceHttp(@Value("${app.ai.service-url:}") String serviceUrl,
			@Value("${app.ai.service-token:}") String serviceToken,
			@Value("${app.ai.demo-org-id:}") Long demoOrgId, JsonMapper jsonMapper) {
		this.base = baseFor(serviceUrl);
		this.serviceToken = serviceToken.strip();
		if (this.serviceToken.chars().anyMatch(c -> c <= ' ' || c >= 127)) {
			throw new IllegalArgumentException("AI_SERVICE_TOKEN must be a printable ASCII bearer token without spaces");
		}
		if (demoOrgId != null && demoOrgId <= 0) {
			throw new IllegalArgumentException("AI_DEMO_ORG_ID must be a positive organization ID");
		}
		this.demoOrgId = demoOrgId;
		this.jsonMapper = jsonMapper;
	}

	/** False when no service URL is set, so every AI feature is off. */
	public boolean isEnabled() {
		return base != null;
	}

	/** A client's deadline, refused at startup unless it is positive. */
	public static Duration positive(Duration timeout, String name) {
		if (timeout.isNegative() || timeout.isZero()) {
			throw new IllegalArgumentException(name + " must be positive");
		}
		return timeout;
	}

	/**
	 * Posts {@code body} as JSON to {@code path} under the service and reads a 2xx answer as {@code type}. The
	 * answer may be null when the service sends {@code null}; the caller checks what it got.
	 *
	 * @throws AiServiceException when the service is unreachable, slower than {@code timeout}, answers outside
	 *         2xx, or sends something unreadable. An interrupted call keeps the thread's interrupt.
	 */
	public <T> T post(String path, Object body, Class<T> type, Duration timeout) throws AiServiceException {
		if (base == null) {
			throw new IllegalStateException("The AI service URL is not set");
		}
		try {
			HttpRequest.Builder request = HttpRequest.newBuilder(base.resolve(path))
					.timeout(timeout)
					.header("Content-Type", "application/json");
			if (demoOrgId != null && CHAT_PATHS.contains(path)) {
				long orgId = OrgContext.current();
				if (orgId != demoOrgId) {
					throw new AiServiceException("is available only to the demo organization");
				}
				request.header("X-Settle-Org-Id", Long.toString(orgId));
			}
			if (!serviceToken.isEmpty()) {
				request.header("Authorization", "Bearer " + serviceToken);
			}
			HttpResponse<String> response = httpClient.send(
					request.POST(HttpRequest.BodyPublishers.ofString(jsonMapper.writeValueAsString(body))).build(),
					HttpResponse.BodyHandlers.ofString());
			if (response.statusCode() < 200 || response.statusCode() >= 300) {
				log.warn("ai-service /{} returned HTTP {}", path, response.statusCode());
				throw new AiServiceException("is unavailable right now");
			}
			return jsonMapper.readValue(response.body(), type);
		}
		catch (HttpTimeoutException e) {
			log.warn("ai-service /{} timed out after {} ms", path, timeout.toMillis());
			throw new AiServiceException("timed out", e);
		}
		catch (IOException e) {
			log.warn("ai-service /{} is unreachable: {}", path, e.getClass().getSimpleName());
			throw new AiServiceException("is unavailable right now", e);
		}
		catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			log.warn("ai-service /{} call was interrupted", path);
			throw new AiServiceException("was interrupted", e);
		}
		catch (JacksonException e) {
			log.warn("ai-service /{} returned an unreadable response", path);
			throw new AiServiceException("returned an unreadable response", e);
		}
	}

	private static URI baseFor(String serviceUrl) {
		if (serviceUrl == null || serviceUrl.isBlank()) {
			return null;
		}
		String normalized = serviceUrl.trim();
		URI base = URI.create(normalized.endsWith("/") ? normalized : normalized + "/");
		if (!("http".equalsIgnoreCase(base.getScheme()) || "https".equalsIgnoreCase(base.getScheme()))
				|| base.getHost() == null || base.getUserInfo() != null
				|| base.getQuery() != null || base.getFragment() != null) {
			throw new IllegalArgumentException(
					"AI service URL must be an HTTP(S) base URL without credentials or query parameters");
		}
		return base;
	}
}
