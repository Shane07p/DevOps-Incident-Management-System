package com.settle.notification.email;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

class ResendEmailClientTest {

	@Test
	void interruptingASendRestoresTheWorkersInterruptStatus() throws Exception {
		CountDownLatch received = new CountDownLatch(1);
		CountDownLatch done = new CountDownLatch(1);
		HttpServer pending = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		pending.createContext("/", exchange -> {
			received.countDown();
			try {
				done.await(5, TimeUnit.SECONDS);
			}
			catch (InterruptedException e) {
				Thread.currentThread().interrupt();
			}
			try (exchange) {
				exchange.sendResponseHeaders(204, -1);
			}
		});
		pending.start();
		try {
			var client = new ResendEmailClient(JsonMapper.builder().build(), "synthetic-key", "alerts@example.test",
					URI.create("http://127.0.0.1:" + pending.getAddress().getPort() + "/emails"), Duration.ofSeconds(10));
			FutureTask<Boolean> interrupted = new FutureTask<>(() -> {
				assertThatThrownBy(() -> client.send("outbox-3", "recipient@example.test", "Test", "Test", "<p>Test</p>"))
						.isInstanceOf(ResendEmailClient.SendFailed.class)
						.hasMessage("Resend request interrupted")
						.hasNoCause();
				return Thread.currentThread().isInterrupted();
			});
			Thread worker = Thread.startVirtualThread(interrupted);

			assertThat(received.await(5, TimeUnit.SECONDS)).isTrue();
			worker.interrupt();

			assertThat(interrupted.get(5, TimeUnit.SECONDS)).isTrue();
		}
		finally {
			done.countDown();
			pending.stop(0);
		}
	}

	@Test
	void invalidAuthorizationHeaderDoesNotExposeTheKey() {
		var client = new ResendEmailClient(JsonMapper.builder().build(), "synthetic\nmalformed-key",
				"alerts@example.test", URI.create("http://127.0.0.1:1/emails"), Duration.ofSeconds(5));

		assertThatThrownBy(() -> client.send("outbox-1", "recipient@example.test", "Test", "Test", "<p>Test</p>"))
				.isInstanceOf(ResendEmailClient.SendFailed.class)
				.hasMessage("Resend request failed")
				.hasNoCause();
	}

	// Java's request timeout stops counting once the headers arrive; a body that then stalls must not hold the
	// only email consumer, and every email queued behind it, past the deadline (review of #315).
	@Test
	void aProviderThatStallsAfterTheHeadersIsCutOffAtTheDeadline() throws Exception {
		HttpServer stalling = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		stalling.createContext("/", exchange -> {
			exchange.sendResponseHeaders(200, 1000);
			OutputStream body = exchange.getResponseBody();
			body.write('{');
			body.flush();
			try {
				Thread.sleep(4_000);
			}
			catch (InterruptedException e) {
				Thread.currentThread().interrupt();
			}
			exchange.close();
		});
		stalling.start();
		try {
			var client = new ResendEmailClient(JsonMapper.builder().build(), "synthetic-key", "alerts@example.test",
					URI.create("http://127.0.0.1:" + stalling.getAddress().getPort() + "/emails"), Duration.ofSeconds(1));
			long started = System.nanoTime();

			assertThatThrownBy(() -> client.send("outbox-2", "recipient@example.test", "Test", "Test", "<p>Test</p>"))
					.isInstanceOf(ResendEmailClient.SendFailed.class)
					.hasMessage("Resend did not answer within 1 s");
			assertThat(Duration.ofNanos(System.nanoTime() - started)).isLessThan(Duration.ofSeconds(3));
		}
		finally {
			stalling.stop(0);
		}
	}
}
