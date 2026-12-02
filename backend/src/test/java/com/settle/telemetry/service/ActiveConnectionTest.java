package com.settle.telemetry.service;

import static org.assertj.core.api.Assertions.assertThat;

import com.settle.telemetry.service.ActiveConnection.Naming;
import java.net.URI;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class ActiveConnectionTest {

	private static final String TOKEN = "glc_secret-read-token";

	private final ActiveConnection connection = new ActiveConnection(URI.create("https://prom.example"), "123", null, null,
			TOKEN, new Naming("service", "requests_total", "status", "duration_seconds", null), null, null);

	@Test
	@DisplayName("Printed or logged, the connection never shows the token")
	void toStringHidesTheToken() {
		assertThat(connection.toString()).doesNotContain(TOKEN).contains("token=<hidden>");
	}

	@Test
	@DisplayName("A store with a user gets Basic; with no user, or a blank one, Bearer")
	void authorizationFollowsTheUser() {
		assertThat(connection.authorization("123")).startsWith("Basic ");
		assertThat(connection.authorization(null)).isEqualTo("Bearer " + TOKEN);
		assertThat(connection.authorization("  ")).isEqualTo("Bearer " + TOKEN);
	}
}
