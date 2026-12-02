package com.settle.monitor.service;

import com.settle.common.error.FieldValidationException;
import java.io.IOException;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.util.Timeout;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.stereotype.Component;

/**
 * One uptime check: a GET that must answer with the monitor's expected status. Redirects are not
 * followed, so a redirect counts as its own status and cannot lead the check to another host. The
 * connection resolves the host through {@link MonitorTargetGuard#resolver()}, so it reaches only an
 * address the guard accepts, even when the name resolves somewhere else after the check (DNS rebinding).
 */
@Component
public class HttpProbe implements DisposableBean {

	private static final Duration CONNECT_TIMEOUT = Duration.ofSeconds(5);

	private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(10);

	private final MonitorTargetGuard guard;

	private final Clock clock;

	private final CloseableHttpClient client;

	private final ExecutorService calls = Executors.newVirtualThreadPerTaskExecutor();

	public HttpProbe(MonitorTargetGuard guard, Clock clock) {
		this.guard = guard;
		this.clock = clock;
		// A backstop only: the call's own deadline in probe() ends a slow target first.
		Timeout limit = Timeout.of(REQUEST_TIMEOUT.plusSeconds(1));
		this.client = HttpClients.custom()
				.setConnectionManager(PoolingHttpClientConnectionManagerBuilder.create()
						.setDnsResolver(guard.resolver())
						.setDefaultConnectionConfig(ConnectionConfig.custom()
								.setConnectTimeout(Timeout.of(CONNECT_TIMEOUT))
								.setSocketTimeout(limit)
								.build())
						.build())
				.setDefaultRequestConfig(RequestConfig.custom()
						.setConnectionRequestTimeout(limit)
						.setResponseTimeout(limit)
						.build())
				.setUserAgent("Settle-uptime-monitor")
				.disableRedirectHandling()
				.disableAutomaticRetries()
				.disableCookieManagement()
				.disableAuthCaching()
				.disableContentCompression()
				.build();
	}

	public ProbeOutcome probe(String url, int expectedStatus) {
		URI target;
		try {
			target = guard.check(url);
		}
		catch (FieldValidationException e) {
			return ProbeOutcome.failed(null, null, "Not checked: " + e.getMessage());
		}
		HttpGet request = new HttpGet(target);
		long started = clock.millis();
		// The whole call, DNS to headers, has one deadline, so no target can hold the worker longer.
		Future<Integer> call = calls.submit(() -> statusOf(target, request));
		try {
			int status = call.get(REQUEST_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
			long elapsed = clock.millis() - started;
			if (status == expectedStatus) {
				return ProbeOutcome.passed(status, elapsed);
			}
			return ProbeOutcome.failed(status, elapsed, "Expected HTTP " + expectedStatus + ", got " + status);
		}
		catch (TimeoutException e) {
			stop(request, call);
			return timedOut(started);
		}
		catch (ExecutionException e) {
			Throwable cause = e.getCause();
			if (cause instanceof SocketTimeoutException) {
				return timedOut(started);
			}
			return couldNotConnect(cause != null ? cause : e);
		}
		catch (InterruptedException e) {
			stop(request, call);
			Thread.currentThread().interrupt();
			return ProbeOutcome.failed(null, null, "The check was interrupted");
		}
	}

	/**
	 * Only the status matters. The connection is dropped instead of reading the body, so a slow or endless
	 * body cannot keep the check running after the headers have arrived.
	 */
	private int statusOf(URI target, HttpGet request) throws IOException {
		ClassicHttpResponse response = client.executeOpen(HttpHost.create(target), request, null);
		int status = response.getCode();
		request.cancel();
		try {
			response.close();
		}
		catch (IOException e) {
			// The connection was already dropped on purpose.
		}
		return status;
	}

	private static void stop(HttpGet request, Future<Integer> call) {
		request.cancel();
		call.cancel(true);
	}

	private ProbeOutcome timedOut(long started) {
		return ProbeOutcome.failed(null, clock.millis() - started, "No answer within " + REQUEST_TIMEOUT.toSeconds() + " seconds");
	}

	private static ProbeOutcome couldNotConnect(Throwable e) {
		return ProbeOutcome.failed(null, null, "Could not connect: " + (e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName()));
	}

	@Override
	public void destroy() throws IOException {
		calls.shutdownNow();
		client.close();
	}
}
