package com.settle.telemetry.service;

import com.settle.common.error.ServiceUnavailableException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

/**
 * The current org's connection, ready to call: addresses checked, token decrypted. Lives only for one request;
 * never logged, never returned.
 *
 * @param prometheus null when the org connected only logs, or its address is refused now
 * @param loki null when the org connected only metrics, or its address is refused now
 * @param prometheusRefused why the saved Prometheus address is refused now, or null
 * @param lokiRefused why the saved Loki address is refused now, or null
 */
public record ActiveConnection(
		URI prometheus,
		String prometheusUser,
		URI loki,
		String lokiUser,
		String token,
		Naming naming,
		String prometheusRefused,
		String lokiRefused
) {

	/** Where to read metrics, or 503 saying why there is nowhere. One store's problem never stops the other. */
	URI metrics() {
		return store(prometheus, prometheusRefused, "Metrics aren't connected for your organization");
	}

	/** Where to read logs, or 503 saying why there is nowhere. */
	URI logs() {
		return store(loki, lokiRefused, "Logs aren't connected for your organization");
	}

	private static URI store(URI base, String refused, String notConnected) {
		if (refused != null) {
			throw new ServiceUnavailableException(refused);
		}
		if (base == null) {
			throw new ServiceUnavailableException(notConnected);
		}
		return base;
	}

	/** How the org's own telemetry is named. Each value was checked against Prometheus's name rules when saved. */
	public record Naming(String serviceLabel, String requestsMetric, String statusLabel, String durationMetric,
			String logServiceLabel) {

		/** The label log lines carry their service in: the org's own log label, or the metrics' one. */
		public String logLabel() {
			return logServiceLabel != null ? logServiceLabel : serviceLabel;
		}
	}

	/** Basic with the store's user, as Grafana Cloud expects, or Bearer when there is no user. */
	String authorization(String user) {
		if (user != null && !user.isBlank()) {
			return "Basic " + Base64.getEncoder().encodeToString((user + ":" + token).getBytes(StandardCharsets.UTF_8));
		}
		return "Bearer " + token;
	}

	@Override
	public String toString() {
		return "ActiveConnection[prometheus=" + prometheus + ", loki=" + loki + ", token=<hidden>]";
	}
}
