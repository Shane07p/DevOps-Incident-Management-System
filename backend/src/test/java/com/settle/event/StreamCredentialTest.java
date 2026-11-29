package com.settle.event;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.settle.auth.security.JwtUserConverter;
import com.settle.auth.security.PersonalAccessTokenFilter;
import com.settle.common.error.UnauthorizedException;
import com.settle.event.service.StreamCredential;
import java.time.Instant;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

class StreamCredentialTest {

	private static final Instant EXPIRY = Instant.parse("2026-11-28T18:00:00Z");

	@Test
	@DisplayName("A session token gives its version and expiry")
	void sessionToken() {
		Jwt jwt = token().claim(JwtUserConverter.TOKEN_VERSION, 3L).build();

		assertThat(StreamCredential.of(jwt)).isEqualTo(StreamCredential.session(3, EXPIRY));
	}

	@Test
	@DisplayName("A personal access token gives its id, even beside a token version")
	void personalAccessToken() {
		Jwt jwt = token().claim(PersonalAccessTokenFilter.PAT_ID, 42L).claim(JwtUserConverter.TOKEN_VERSION, 3L).build();

		assertThat(StreamCredential.of(jwt)).isEqualTo(StreamCredential.personalAccessToken(42L, EXPIRY));
	}

	@Test
	@DisplayName("A token with neither cannot open a stream")
	void neither() {
		Jwt jwt = token().claim("org", 1L).build();

		assertThatThrownBy(() -> StreamCredential.of(jwt)).isInstanceOf(UnauthorizedException.class);
	}

	private static Jwt.Builder token() {
		return Jwt.withTokenValue("t").header("alg", "none").subject("7").expiresAt(EXPIRY);
	}
}
