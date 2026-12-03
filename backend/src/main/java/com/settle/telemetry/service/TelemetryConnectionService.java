package com.settle.telemetry.service;

import com.settle.audit.entity.AuditAction;
import com.settle.audit.entity.AuditItemType;
import com.settle.audit.service.AuditService;
import com.settle.auth.entity.AppUser;
import com.settle.auth.repository.AppUserRepository;
import com.settle.common.error.ConflictException;
import com.settle.common.error.FieldValidationException;
import com.settle.common.error.NotFoundException;
import com.settle.common.error.ServiceUnavailableException;
import com.settle.common.error.UniqueKeys;
import com.settle.common.tenancy.OrgContext;
import com.settle.telemetry.dto.TelemetryConnectionRequest;
import com.settle.telemetry.dto.TelemetryConnectionResponse;
import com.settle.telemetry.dto.TelemetryTestResponse;
import com.settle.telemetry.entity.TelemetryConnection;
import com.settle.telemetry.repository.TelemetryConnectionRepository;
import com.settle.telemetry.service.ActiveConnection.Naming;
import java.net.URI;
import java.time.Clock;
import java.util.Map;
import java.util.regex.Pattern;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Each org's own Grafana connection (D49, #260): an Admin saves where its Prometheus and Loki are and a
 * read-only token; telemetry reads only through it. There is no server-wide fallback, so an org with no
 * connection gets 503 and never anyone else's data.
 */
@Service
@RequiredArgsConstructor
public class TelemetryConnectionService {

	static final String NOT_CONNECTED = "Telemetry isn't connected for your organization";

	static final String NOT_CONNECTED_STORE = "not connected";

	private static final String STALE_SETTINGS = "Someone else changed these settings; reload to see their changes";

	/** Common Prometheus conventions, used when an org leaves a naming field empty. */
	static final Naming DEFAULT_NAMING = new Naming("service", "http_requests_total", "status",
			"http_request_duration_seconds", null);

	// Prometheus's own name rules. A value that passes can sit inside a query with no escaping.
	private static final Pattern METRIC_NAME = Pattern.compile("[a-zA-Z_:][a-zA-Z0-9_:]*");

	private static final Pattern LABEL_NAME = Pattern.compile("[a-zA-Z_][a-zA-Z0-9_]*");

	private final TelemetryConnectionRepository connections;

	private final TokenCipher cipher;

	private final TelemetryHttp http;

	private final AuditService auditService;

	private final AppUserRepository users;

	private final Clock clock;

	@Transactional(readOnly = true)
	public TelemetryConnectionResponse get() {
		return connections.findFirstByOrderByIdAsc()
				.map(TelemetryConnectionService::toResponse)
				.orElseGet(() -> new TelemetryConnectionResponse(false, null, null, null, null, false,
						DEFAULT_NAMING.serviceLabel(), DEFAULT_NAMING.requestsMetric(), DEFAULT_NAMING.statusLabel(),
						DEFAULT_NAMING.durationMetric(), null, null, null, null));
	}

	@Transactional
	public TelemetryConnectionResponse save(TelemetryConnectionRequest request, long actorId) {
		TelemetryConnection connection = connections.findFirstByOrderByIdAsc().orElse(null);
		requireVersion(connection, request.expectedVersion());

		String prometheusUrl = blankToNull(request.prometheusUrl());
		String lokiUrl = blankToNull(request.lokiUrl());
		if (prometheusUrl == null && lokiUrl == null) {
			throw new FieldValidationException("prometheusUrl", "Enter the Prometheus URL, the Loki URL, or both");
		}
		if (prometheusUrl != null) {
			http.checkUrl("prometheusUrl", prometheusUrl);
		}
		if (lokiUrl != null) {
			http.checkUrl("lokiUrl", lokiUrl);
		}
		TelemetryConnection.Settings settings = new TelemetryConnection.Settings(
				prometheusUrl == null ? null : prometheusUrl.strip(),
				user("prometheusUser", request.prometheusUser()),
				lokiUrl == null ? null : lokiUrl.strip(),
				user("lokiUser", request.lokiUser()),
				name("serviceLabel", request.serviceLabel(), DEFAULT_NAMING.serviceLabel(), LABEL_NAME, 100),
				name("requestsMetric", request.requestsMetric(), DEFAULT_NAMING.requestsMetric(), METRIC_NAME, 200),
				name("statusLabel", request.statusLabel(), DEFAULT_NAMING.statusLabel(), LABEL_NAME, 100),
				name("durationMetric", request.durationMetric(), DEFAULT_NAMING.durationMetric(), METRIC_NAME, 200),
				// Left empty, logs use the service label above.
				name("logServiceLabel", request.logServiceLabel(), null, LABEL_NAME, 100));

		AppUser actor = users.findById(actorId)
				.orElseThrow(() -> new NotFoundException("User " + actorId + " not found"));
		String token = blankToNull(request.token());
		String ciphertext = token == null ? null : cipher.encrypt(OrgContext.current(), token.strip());

		if (connection == null) {
			if (ciphertext == null) {
				throw new FieldValidationException("token", "Enter the read-only token");
			}
			connection = new TelemetryConnection(settings, ciphertext, actor, clock.instant());
		}
		else {
			connection.change(settings, ciphertext, actor, clock.instant());
		}
		TelemetryConnection saved;
		try {
			saved = connections.saveAndFlush(connection);
		}
		catch (OptimisticLockingFailureException e) {
			throw new ConflictException(STALE_SETTINGS);
		}
		catch (DataIntegrityViolationException e) {
			if (UniqueKeys.violated(e, "telemetry_connection_org_key")) {
				throw new ConflictException(STALE_SETTINGS);
			}
			throw e;
		}
		auditService.record(actor, AuditAction.TELEMETRY_CONNECTED, AuditItemType.ORG, OrgContext.current(),
				"prometheus: " + nullToDash(saved.getPrometheusUrl()) + ", loki: " + nullToDash(saved.getLokiUrl())
						+ (ciphertext != null ? ", token replaced" : ""));
		return toResponse(saved);
	}

	private static void requireVersion(TelemetryConnection connection, Long expectedVersion) {
		if (expectedVersion == null) {
			if (connection != null) {
				throw new FieldValidationException("expectedVersion", "Load the current connection before saving");
			}
		}
		else if (connection == null || connection.getVersion() != expectedVersion) {
			throw new ConflictException(STALE_SETTINGS);
		}
	}

	@Transactional
	public void delete(long actorId) {
		connections.findFirstByOrderByIdAsc().ifPresent(connection -> {
			AppUser actor = users.findById(actorId)
					.orElseThrow(() -> new NotFoundException("User " + actorId + " not found"));
			connections.delete(connection);
			auditService.record(actor, AuditAction.TELEMETRY_DISCONNECTED, AuditItemType.ORG, OrgContext.current(),
					"Grafana connection removed");
		});
	}

	/**
	 * The current org's connection, ready to call; 503 when there is none. Addresses are checked again here, each
	 * on its own: a store whose address is refused now (or whose host is gone) is reported by that store, and the
	 * other one still works. Not transactional on purpose: the repository reads in its own short transaction, and
	 * the DNS lookups that follow never hold a database connection.
	 */
	public ActiveConnection current() {
		TelemetryConnection connection = connections.findFirstByOrderByIdAsc()
				.orElseThrow(() -> new ServiceUnavailableException(NOT_CONNECTED));
		Rechecked prometheus = recheck("Prometheus", connection.getPrometheusUrl());
		Rechecked loki = recheck("Loki", connection.getLokiUrl());
		String token = cipher.decrypt(connection.getOrgId(), connection.getTokenCiphertext());
		return new ActiveConnection(prometheus.uri(), connection.getPrometheusUser(), loki.uri(), connection.getLokiUser(),
				token, new Naming(connection.getServiceLabel(), connection.getRequestsMetric(), connection.getStatusLabel(),
						connection.getDurationMetric(), connection.getLogServiceLabel()), prometheus.refused(), loki.refused());
	}

	/** Tries each saved store with a cheap read. Runs outside any transaction: the calls can take seconds. */
	public TelemetryTestResponse test() {
		ActiveConnection connection = current();
		// A store the org left out is reported, not called: either one may be missing (logs only, metrics only).
		String prometheus = connection.prometheusRefused() != null ? connection.prometheusRefused()
				: connection.prometheus() == null ? NOT_CONNECTED_STORE
				: probe(connection.prometheus(), prometheusPath(connection.prometheus(), "/query"),
						Map.of("query", "vector(1)"), connection.authorization(connection.prometheusUser()), "Metrics");
		String loki = connection.lokiRefused() != null ? connection.lokiRefused()
				: connection.loki() == null ? NOT_CONNECTED_STORE
				: probe(connection.loki(), "/loki/api/v1/labels", Map.of(),
						connection.authorization(connection.lokiUser()), "Logs");
		return new TelemetryTestResponse(prometheus, loki);
	}

	/** Grafana Cloud's Prometheus address ends in /api/prom and serves /api/v1 under it; a plain one serves it at the root. */
	static String prometheusPath(URI prometheus, String endpoint) {
		String base = prometheus.toString().replaceAll("/+$", "");
		return (base.endsWith("/api/v1") ? "" : "/api/v1") + endpoint;
	}

	private String probe(URI base, String path, Map<String, String> params, String authorization, String store) {
		try {
			http.get(base, path, params, authorization, store);
			return "ok";
		}
		catch (ServiceUnavailableException e) {
			return e.getMessage();
		}
	}

	private Rechecked recheck(String store, String url) {
		if (url == null) {
			return new Rechecked(null, null);
		}
		try {
			return new Rechecked(http.checkUrl("url", url), null);
		}
		catch (FieldValidationException e) {
			return new Rechecked(null, "The saved " + store + " URL is refused now; check it in Settings");
		}
	}

	/** A saved store's address after its check: the address to call, or why it is refused now. */
	private record Rechecked(URI uri, String refused) {
	}

	private static TelemetryConnectionResponse toResponse(TelemetryConnection connection) {
		return new TelemetryConnectionResponse(true, connection.getPrometheusUrl(), connection.getPrometheusUser(),
				connection.getLokiUrl(), connection.getLokiUser(), true, connection.getServiceLabel(),
				connection.getRequestsMetric(), connection.getStatusLabel(), connection.getDurationMetric(),
				connection.getLogServiceLabel(), connection.getUpdatedAt(), connection.getUpdatedBy().getDisplayName(),
				connection.getVersion());
	}

	private static String user(String field, String value) {
		String user = blankToNull(value);
		if (user != null && (user.contains(":") || user.chars().anyMatch(Character::isISOControl))) {
			throw new FieldValidationException(field, "must not contain a colon or control characters");
		}
		return user == null ? null : user.strip();
	}

	private static String name(String field, String value, String fallback, Pattern rule, int max) {
		String name = blankToNull(value);
		if (name == null) {
			return fallback;
		}
		name = name.strip();
		if (name.length() > max || !rule.matcher(name).matches()) {
			throw new FieldValidationException(field, "must be a valid Prometheus name: letters, digits, and _"
					+ (rule == METRIC_NAME ? " or :" : "") + ", not starting with a digit");
		}
		return name;
	}

	private static String blankToNull(String value) {
		return value == null || value.isBlank() ? null : value;
	}

	private static String nullToDash(String value) {
		return value == null ? "-" : value;
	}
}
