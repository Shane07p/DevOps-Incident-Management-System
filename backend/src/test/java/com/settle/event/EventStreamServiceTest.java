package com.settle.event;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.settle.auth.entity.AppUser;
import com.settle.auth.entity.PersonalAccessToken;
import com.settle.auth.repository.PersonalAccessTokenRepository;
import com.settle.event.service.EventStreamService;
import com.settle.event.service.StreamCredential;
import com.settle.org.entity.Membership;
import com.settle.org.repository.MembershipRepository;
import java.io.IOException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

class EventStreamServiceTest {

	private static final Instant NOW = Instant.parse("2026-11-28T10:00:00Z");

	/** A signed-in session whose token is version 0 and good for another hour. */
	private static final StreamCredential SESSION = StreamCredential.session(0, NOW.plus(Duration.ofHours(1)));

	private final MembershipRepository memberships = mock(MembershipRepository.class);

	private final PersonalAccessTokenRepository tokens = mock(PersonalAccessTokenRepository.class);

	private final AtomicReference<Instant> now = new AtomicReference<>(NOW);

	private EventStreamService streams;

	@BeforeEach
	void setUp() {
		Clock clock = new Clock() {
			@Override
			public java.time.ZoneId getZone() {
				return ZoneOffset.UTC;
			}

			@Override
			public Clock withZone(java.time.ZoneId zone) {
				return this;
			}

			@Override
			public Instant instant() {
				return now.get();
			}
		};
		streams = new EventStreamService(memberships, tokens, clock);
		for (long user = 1; user <= 8; user++) {
			member(1L, user, true, 0);
			member(2L, user, true, 0);
		}
	}

	@Test
	void heartbeatSendsPingAndRemovesADeadEmitter() throws Exception {
		var live = mock(SseEmitter.class);
		var dead = mock(SseEmitter.class);
		streams.subscribe(1L, 1L, SESSION, live);
		streams.subscribe(1L, 2L, SESSION, dead);
		doThrow(new IOException("Disconnected")).when(dead).send(any(SseEmitter.SseEventBuilder.class));
		streams.heartbeat();
		assertThat(streams.getSubscriberCount(1L)).isEqualTo(1);
		verify(dead).complete();
		var sent = ArgumentCaptor.forClass(SseEmitter.SseEventBuilder.class);
		verify(live, org.mockito.Mockito.times(2)).send(sent.capture());
		assertThat(sent.getValue().build()).anyMatch(d -> d.getData().toString().contains(": ping"));
	}

	@Test
	void sixthStreamCompletesOldestWithoutEvictingOtherUsersOrOrgs() {
		List<SseEmitter> firstUser = new ArrayList<>();
		for (int i = 0; i < 5; i++) {
			var emitter = mock(SseEmitter.class);
			firstUser.add(emitter);
			streams.subscribe(1L, 7L, SESSION, emitter);
		}
		var otherUser = mock(SseEmitter.class);
		var otherOrg = mock(SseEmitter.class);
		streams.subscribe(1L, 8L, SESSION, otherUser);
		streams.subscribe(2L, 7L, SESSION, otherOrg);
		streams.subscribe(1L, 7L, SESSION, mock(SseEmitter.class));
		verify(firstUser.getFirst()).complete();
		for (var emitter : firstUser.subList(1, 5)) verify(emitter, never()).complete();
		verify(otherUser, never()).complete();
		verify(otherOrg, never()).complete();
		assertThat(streams.getSubscriberCount(1L)).isEqualTo(6);
		assertThat(streams.getSubscriberCount(2L)).isEqualTo(1);
	}

	@Test
	void streamTimeoutIsFiniteAndCompletionRemovesRegistration() {
		SseEmitter finite = streams.subscribe(1L, 7L, StreamCredential.session(0, NOW.plus(Duration.ofHours(8))));
		assertThat(finite.getTimeout()).isEqualTo(30 * 60 * 1000L);
		var emitter = mock(SseEmitter.class);
		streams.subscribe(2L, 7L, SESSION, emitter);
		var callback = ArgumentCaptor.forClass(Runnable.class);
		verify(emitter).onCompletion(callback.capture());
		callback.getValue().run();
		assertThat(streams.getSubscriberCount(2L)).isZero();
	}

	@Test
	@DisplayName("A stream lasts no longer than the token it was opened with")
	void streamEndsWhenItsTokenExpires() {
		SseEmitter emitter = streams.subscribe(2L, 7L, StreamCredential.session(0, NOW.plus(Duration.ofMinutes(10))));
		assertThat(emitter.getTimeout()).isEqualTo(Duration.ofMinutes(10).toMillis());

		var expiring = mock(SseEmitter.class);
		var live = mock(SseEmitter.class);
		streams.subscribe(1L, 8L, StreamCredential.session(0, NOW.plus(Duration.ofMinutes(10))), expiring);
		streams.subscribe(1L, 7L, SESSION, live);
		now.set(NOW.plus(Duration.ofMinutes(10)));
		streams.heartbeat();

		verify(expiring).complete();
		verify(live, never()).complete();
		assertThat(streams.getSubscriberCount(1L)).isEqualTo(1);
	}

	@Test
	@DisplayName("Logging out, or a role change, ends the session's open streams at the next heartbeat")
	void streamEndsWhenTheTokenVersionMoves() {
		var stream = mock(SseEmitter.class);
		var otherUser = mock(SseEmitter.class);
		streams.subscribe(1L, 7L, SESSION, stream);
		streams.subscribe(1L, 8L, SESSION, otherUser);
		member(1L, 7L, true, 1);

		streams.heartbeat();

		verify(stream).complete();
		verify(otherUser, never()).complete();
		assertThat(streams.getSubscriberCount(1L)).isEqualTo(1);
	}

	@Test
	@DisplayName("A disabled member, or one who left the org, loses their streams at the next heartbeat")
	void streamEndsWhenTheMembershipIsDisabledOrGone() {
		var disabled = mock(SseEmitter.class);
		var gone = mock(SseEmitter.class);
		streams.subscribe(1L, 7L, SESSION, disabled);
		streams.subscribe(1L, 8L, SESSION, gone);
		member(1L, 7L, false, 0);
		when(memberships.findByUserIdAndOrgId(8L, 1L)).thenReturn(Optional.empty());

		streams.heartbeat();

		verify(disabled).complete();
		verify(gone).complete();
		assertThat(streams.getSubscriberCount(1L)).isZero();
	}

	@Test
	@DisplayName("A stream opened with a personal access token ends when that token is revoked")
	void personalAccessTokenStreamEndsWhenRevoked() {
		PersonalAccessToken token = mock(PersonalAccessToken.class);
		when(tokens.findById(42L)).thenReturn(Optional.of(token));
		var stream = mock(SseEmitter.class);
		streams.subscribe(1L, 7L, StreamCredential.personalAccessToken(42L, NOW.plus(Duration.ofDays(30))), stream);

		streams.heartbeat();
		verify(stream, never()).complete();

		when(token.isRevoked()).thenReturn(true);
		streams.heartbeat();
		verify(stream).complete();
	}

	private void member(long orgId, long userId, boolean enabled, int tokenVersion) {
		AppUser user = mock(AppUser.class);
		when(user.getTokenVersion()).thenReturn(tokenVersion);
		Membership membership = mock(Membership.class);
		when(membership.isEnabled()).thenReturn(enabled);
		when(membership.getUser()).thenReturn(user);
		when(memberships.findByUserIdAndOrgId(userId, orgId)).thenReturn(Optional.of(membership));
	}
}
