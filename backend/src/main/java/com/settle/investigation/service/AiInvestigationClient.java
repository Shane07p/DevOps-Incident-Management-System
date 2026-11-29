package com.settle.investigation.service;

import com.settle.common.ai.AiServiceException;
import com.settle.common.ai.AiServiceHttp;
import com.settle.common.error.ServiceUnavailableException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
@Slf4j
public class AiInvestigationClient {

	private final AiServiceHttp ai;

	private final Duration timeout;

	public AiInvestigationClient(AiServiceHttp ai, @Value("${app.ai.investigation.timeout:20s}") Duration timeout) {
		this.ai = ai;
		this.timeout = AiServiceHttp.positive(timeout, "AI investigation timeout");
	}

	public boolean isEnabled() {
		return ai.isEnabled();
	}

	/** The result, or a 503 when AI is off, fails, or reports that its model failed or ran out of time. */
	public AiInvestigationResult investigate(AiInvestigationRequest payload) {
		if (!isEnabled()) {
			throw new ServiceUnavailableException("AI investigation service is not set up on this server");
		}
		AiInvestigationResult result;
		try {
			result = ai.post("investigate", payload, AiInvestigationResult.class, timeout);
		}
		catch (AiServiceException e) {
			throw new ServiceUnavailableException("AI investigation service " + e.getMessage(), e);
		}
		if (result == null || "provider_error".equals(result.status()) || "timeout".equals(result.status())) {
			log.warn("AI investigation could not complete: status={}", result != null ? result.status() : "null");
			throw new ServiceUnavailableException("AI investigation service is unavailable or timed out");
		}
		return result;
	}

	public record AiInvestigationRequest(
			String service,
			String incidentStart,
			String incidentEnd,
			String description,
			EvidenceBundle evidenceBundle
	) {
	}

	public record EvidenceBundle(
			IncidentEvidenceContext incident,
			List<TimelineBundleItem> timeline,
			List<DeployBundleItem> deploys,
			List<LogBundleItem> logs,
			List<MetricBundleSeries> metrics
	) {
	}

	public record IncidentEvidenceContext(
			Long id,
			String reference,
			String title,
			String description,
			String service,
			String severity,
			String status,
			Instant createdAt
	) {
	}

	public record TimelineBundleItem(
			Long id,
			String eventType,
			String actor,
			String details,
			Instant recordedAt
	) {
	}

	public record DeployBundleItem(
			Long id,
			String service,
			String version,
			String commit,
			String author,
			Instant deployedAt
	) {
	}

	public record LogBundleItem(
			String id,
			Instant timestamp,
			String level,
			String message,
			Map<String, Object> attributes
	) {
	}

	public record MetricBundlePoint(
			Instant timestamp,
			double value
	) {
	}

	public record MetricBundleSeries(
			String metric,
			String serviceName,
			List<MetricBundlePoint> points
	) {
	}

	public record AiInvestigationResult(
			boolean aiGenerated,
			String status,
			String summary,
			List<AiHypothesis> hypotheses,
			List<AiEvidenceItem> evidence,
			List<String> suggestedActions,
			int stepsTaken,
			int tokensUsed,
			double durationMs
	) {
	}

	public record AiHypothesis(
			String hypothesis,
			double confidence,
			List<String> evidenceRefs,
			String reasoning
	) {
	}

	public record AiEvidenceItem(
			String id,
			String sourceTool,
			String evidenceType,
			String content
	) {
	}
}
