package com.settle.event.service;

import com.settle.auth.repository.PersonalAccessTokenRepository;
import com.settle.common.tenancy.OrgContext;
import com.settle.event.dto.IncidentChangedNotification;
import com.settle.org.entity.Membership;
import com.settle.org.repository.MembershipRepository;
import java.io.IOException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

/**
 * In-memory registry of server-sent event emitters per organization (D46).
 * Delivers incident change events only to subscribers of the matching org.
 *
 * <p>A stream is authorized once, when it opens, and then checked again at every heartbeat the way a request is
 * checked: it ends when its token expires, when its person logs out or changes role (the token version moves),
 * is disabled or leaves the org, or when its personal access token is revoked. So no stream outlives the access
 * it was opened with by more than one heartbeat.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class EventStreamService {

	private static final long STREAM_TIMEOUT_MS = Duration.ofMinutes(30).toMillis();
	private static final int MAX_STREAMS_PER_USER = 5;

	private final MembershipRepository memberships;

	private final PersonalAccessTokenRepository personalAccessTokens;

	private final Clock clock;

	private final Map<Subscriber, Deque<Registration>> subscriptions = new HashMap<>();

	/** A stream for this person, which ends at the latest when the token it was opened with expires. */
	public SseEmitter subscribe(Long orgId, Long userId, StreamCredential credential) {
		long timeout = STREAM_TIMEOUT_MS;
		if (credential.expiresAt() != null) {
			long untilExpiry = Duration.between(clock.instant(), credential.expiresAt()).toMillis();
			timeout = Math.max(1, Math.min(timeout, untilExpiry));
		}
		return subscribe(orgId, userId, credential, new SseEmitter(timeout));
	}

	public SseEmitter subscribe(Long orgId, Long userId, StreamCredential credential, SseEmitter emitter) {
		Subscriber subscriber = new Subscriber(orgId, userId);
		emitter.onCompletion(() -> remove(subscriber, emitter));
		emitter.onTimeout(() -> remove(subscriber, emitter));
		emitter.onError(e -> remove(subscriber, emitter));
		SseEmitter oldest = register(subscriber, new Registration(emitter, credential));
		if (oldest != null) oldest.complete();
		send(new Stream(subscriber, emitter, credential), SseEmitter.event().comment("connected"));
		return emitter;
	}

	public void broadcastIncidentChanged(Long orgId, Long incidentId) {
		for (Stream stream : snapshot(orgId)) {
			send(stream, SseEmitter.event().name("incident-changed")
					.data(new IncidentChangedNotification(incidentId)));
		}
	}

	/** Keeps live streams open, and ends every stream whose access has gone since the last one. */
	@Scheduled(fixedDelay = 25_000)
	public void heartbeat() {
		Instant now = clock.instant();
		Map<Subscriber, Optional<Membership>> members = new HashMap<>();
		for (Stream stream : snapshot(null)) {
			Optional<Membership> membership = members.computeIfAbsent(stream.subscriber(), this::enabledMembership);
			if (stillAllowed(stream.credential(), membership, now)) {
				send(stream, SseEmitter.event().comment(" ping"));
			}
			else {
				end(stream);
			}
		}
	}

	public synchronized int getSubscriberCount(Long orgId) {
		return subscriptions.entrySet().stream().filter(e -> e.getKey().orgId().equals(orgId))
				.mapToInt(e -> e.getValue().size()).sum();
	}

	private Optional<Membership> enabledMembership(Subscriber subscriber) {
		return OrgContext.runAsRoot(() -> memberships.findByUserIdAndOrgId(subscriber.userId(), subscriber.orgId()))
				.filter(Membership::isEnabled);
	}

	/** The checks a request with the same token would pass now (JwtUserConverter, PersonalAccessTokenService). */
	private boolean stillAllowed(StreamCredential credential, Optional<Membership> membership, Instant now) {
		if (membership.isEmpty() || credential.expired(now)) {
			return false;
		}
		if (credential.personalAccessTokenId() != null) {
			return OrgContext.runAsRoot(() -> personalAccessTokens.findById(credential.personalAccessTokenId()))
					.filter(token -> !token.isRevoked() && !token.isExpired(now))
					.isPresent();
		}
		return credential.tokenVersion() != null && credential.tokenVersion() == membership.get().getUser().getTokenVersion();
	}

	private synchronized SseEmitter register(Subscriber subscriber, Registration registration) {
		Deque<Registration> registrations = subscriptions.computeIfAbsent(subscriber, key -> new ArrayDeque<>());
		registrations.addLast(registration);
		return registrations.size() > MAX_STREAMS_PER_USER ? registrations.removeFirst().emitter() : null;
	}

	private synchronized void remove(Subscriber subscriber, SseEmitter emitter) {
		Deque<Registration> registrations = subscriptions.get(subscriber);
		if (registrations != null) {
			registrations.removeIf(registration -> registration.emitter() == emitter);
			if (registrations.isEmpty()) subscriptions.remove(subscriber);
		}
	}

	private synchronized List<Stream> snapshot(Long orgId) {
		List<Stream> streams = new ArrayList<>();
		subscriptions.forEach((subscriber, registrations) -> {
			if (orgId == null || subscriber.orgId().equals(orgId)) {
				for (Registration registration : registrations) {
					streams.add(new Stream(subscriber, registration.emitter(), registration.credential()));
				}
			}
		});
		return streams;
	}

	private void send(Stream stream, SseEmitter.SseEventBuilder event) {
		try {
			stream.emitter().send(event);
		}
		catch (IOException | IllegalStateException failure) {
			end(stream);
			log.debug("Removed failed SSE stream in org {}", stream.subscriber().orgId(), failure);
		}
	}

	private void end(Stream stream) {
		remove(stream.subscriber(), stream.emitter());
		stream.emitter().complete();
	}

	private record Subscriber(Long orgId, Long userId) { }
	private record Registration(SseEmitter emitter, StreamCredential credential) { }
	private record Stream(Subscriber subscriber, SseEmitter emitter, StreamCredential credential) { }
}
