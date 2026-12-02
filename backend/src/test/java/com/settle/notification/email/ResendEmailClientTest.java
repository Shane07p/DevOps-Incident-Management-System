package com.settle.notification.email;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.net.URI;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

class ResendEmailClientTest {

	@Test
	void invalidAuthorizationHeaderDoesNotExposeTheKey() {
		var client = new ResendEmailClient(JsonMapper.builder().build(), "synthetic\nmalformed-key",
				"alerts@example.test", URI.create("http://127.0.0.1:1/emails"));

		assertThatThrownBy(() -> client.send("outbox-1", "recipient@example.test", "Test", "Test", "<p>Test</p>"))
				.isInstanceOf(ResendEmailClient.SendFailed.class)
				.hasMessage("Resend request failed")
				.hasNoCause();
	}
}
