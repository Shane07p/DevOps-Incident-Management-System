package com.settle.event.service;

import com.settle.auth.security.JwtUserConverter;
import com.settle.auth.security.PersonalAccessTokenFilter;
import com.settle.common.error.UnauthorizedException;
import java.time.Instant;
import org.springframework.security.oauth2.jwt.Jwt;

/**
 * What an event stream was opened with, so the stream can be checked again for as long as it stays open: a
 * signed-in session's token version, or the id of a personal access token, and when the token expires.
 *
 * @param expiresAt null when the token never expires
 */
public record StreamCredential(Integer tokenVersion, Long personalAccessTokenId, Instant expiresAt) {

	public static StreamCredential session(int tokenVersion, Instant expiresAt) {
		return new StreamCredential(tokenVersion, null, expiresAt);
	}

	public static StreamCredential personalAccessToken(long id, Instant expiresAt) {
		return new StreamCredential(null, id, expiresAt);
	}

	/** From the request's token: a personal access token carries its id, a session token its version. */
	public static StreamCredential of(Jwt jwt) {
		if (jwt.getClaim(PersonalAccessTokenFilter.PAT_ID) instanceof Number id) {
			return personalAccessToken(id.longValue(), jwt.getExpiresAt());
		}
		if (jwt.getClaim(JwtUserConverter.TOKEN_VERSION) instanceof Number version) {
			return session(version.intValue(), jwt.getExpiresAt());
		}
		throw new UnauthorizedException("Authentication required");
	}

	boolean expired(Instant now) {
		return expiresAt != null && !now.isBefore(expiresAt);
	}
}
