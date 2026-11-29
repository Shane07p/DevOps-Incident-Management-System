package com.settle.investigation.service;

import com.settle.common.ai.AiServiceException;
import com.settle.common.ai.AiServiceHttp;
import com.settle.common.error.ServiceUnavailableException;
import com.settle.investigation.dto.DraftKind;
import com.settle.investigation.dto.PostmortemDraftDto;
import com.settle.investigation.service.AiInvestigationClient.IncidentEvidenceContext;
import com.settle.investigation.service.AiInvestigationClient.TimelineBundleItem;
import java.time.Duration;
import java.time.LocalDate;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class AiDraftClient {

	private final AiServiceHttp ai;

	private final Duration timeout;

	public AiDraftClient(AiServiceHttp ai, @Value("${app.ai.draft.timeout:20s}") Duration timeout) {
		this.ai = ai;
		this.timeout = AiServiceHttp.positive(timeout, "AI draft timeout");
	}

	public boolean isEnabled() {
		return ai.isEnabled();
	}

	/** The draft, or a 503 when AI is off, fails, or sends nothing. */
	public AiDraftResult generateDraft(AiDraftRequest payload) {
		if (!isEnabled()) {
			throw new ServiceUnavailableException("AI drafting service is not set up on this server");
		}
		AiDraftResult result;
		try {
			result = ai.post("draft", payload, AiDraftResult.class, timeout);
		}
		catch (AiServiceException e) {
			throw new ServiceUnavailableException("AI drafting service " + e.getMessage(), e);
		}
		if (result == null) {
			throw new ServiceUnavailableException("AI drafting service returned an empty response");
		}
		return result;
	}

	public record AiDraftRequest(
			DraftKind kind,
			IncidentEvidenceContext incident,
			List<TimelineBundleItem> timeline,
			List<HypothesisInput> hypotheses,
			List<FollowUpInput> followUps,
			List<String> acceptedActions
	) {
	}

	public record HypothesisInput(
			int rank,
			String title,
			double confidence
	) {
	}

	public record FollowUpInput(
			String title,
			String kind,
			String owner,
			LocalDate dueDate,
			String status
	) {
	}

	public record AiDraftResult(
			boolean aiGenerated,
			DraftKind kind,
			String text,
			PostmortemDraftDto postmortem
	) {
	}
}
