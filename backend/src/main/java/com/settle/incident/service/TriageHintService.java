package com.settle.incident.service;

import com.settle.catalog.entity.Severity;
import com.settle.catalog.repository.ServiceRepository;
import com.settle.common.ai.AiServiceException;
import com.settle.common.ai.AiServiceHttp;
import com.settle.incident.dto.TriageHintRequest;
import com.settle.incident.dto.TriageHintResponse;
import com.settle.incident.dto.TriageHintServiceDto;
import com.settle.incident.dto.TriageSimilarIncidentDto;
import java.time.Duration;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * An AI triage hint for an incident being declared (AI-4): its similar past incidents and the org's services go
 * to ai-service's /triage, and the answer comes back only with a real severity, and with a service only when it is
 * one of the org's.
 *
 * <p>Empty when AI is off, fails, times out or answers something unusable; the controller then returns a 503 so
 * the form hides the hint without blocking the declaration. No transaction is held while ai-service works.
 */
@Service
@Slf4j
public class TriageHintService {

	private final AiServiceHttp ai;

	private final Duration timeout;

	private final IncidentSimilarityService similarity;

	private final ServiceRepository services;

	public TriageHintService(
			AiServiceHttp ai,
			@Value("${app.ai.triage.timeout:5s}") Duration timeout,
			IncidentSimilarityService similarity,
			ServiceRepository services) {
		this.ai = ai;
		this.timeout = AiServiceHttp.positive(timeout, "AI triage timeout");
		this.similarity = similarity;
		this.services = services;
	}

	public Optional<TriageHintResponse> hint(TriageHintRequest request) {
		if (!ai.isEnabled()) {
			return Optional.empty();
		}
		List<TriageSimilarIncidentDto> similar = similarity.findSimilarForTriage(request.title(), request.description());
		List<TriageHintServiceDto> orgServices = services.findAllByOrderByNameAsc().stream()
				.map(service -> new TriageHintServiceDto(service.getId(), service.getName()))
				.toList();
		return fetchHint(request, similar, orgServices);
	}

	Optional<TriageHintResponse> fetchHint(
			TriageHintRequest request,
			List<TriageSimilarIncidentDto> similar,
			List<TriageHintServiceDto> orgServices) {
		if (!ai.isEnabled()) {
			return Optional.empty();
		}
		AiTriageResponse answer;
		try {
			answer = ai.post("triage", new AiTriageRequest(request.title(), request.description(), similar, orgServices),
					AiTriageResponse.class, timeout);
		}
		catch (AiServiceException e) {
			return Optional.empty();
		}
		if (answer == null || answer.severity() == null || answer.reason() == null) {
			log.warn("AI triage service returned an unusable response");
			return Optional.empty();
		}
		Severity severity;
		try {
			severity = Severity.valueOf(answer.severity().trim().toUpperCase(Locale.ROOT));
		}
		catch (IllegalArgumentException e) {
			log.warn("AI triage service returned invalid severity '{}'; ignoring hint", answer.severity());
			return Optional.empty();
		}
		return Optional.of(new TriageHintResponse(severity, suggestedService(answer.service(), orgServices), answer.reason()));
	}

	/** The suggested service, only when it is one of the org's; otherwise none, and the severity still stands. */
	private static TriageHintServiceDto suggestedService(AiServiceDto suggested, List<TriageHintServiceDto> orgServices) {
		if (suggested == null || suggested.id() == null || suggested.name() == null) {
			return null;
		}
		if (orgServices.stream().noneMatch(service -> suggested.id().equals(service.id()))) {
			log.warn("AI triage suggested service id {} not in organization services; returning null service", suggested.id());
			return null;
		}
		return new TriageHintServiceDto(suggested.id(), suggested.name());
	}

	private record AiTriageRequest(
			String title,
			String description,
			List<TriageSimilarIncidentDto> similar_incidents,
			List<TriageHintServiceDto> services) {
	}

	private record AiServiceDto(Long id, String name) {
	}

	private record AiTriageResponse(boolean aiGenerated, String severity, AiServiceDto service, String reason) {
	}
}
