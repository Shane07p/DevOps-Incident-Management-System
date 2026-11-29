package com.settle.incident.service;

import com.settle.common.ai.AiServiceException;
import com.settle.common.ai.AiServiceHttp;
import java.time.Duration;
import java.util.List;
import java.util.Optional;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
@Slf4j
public class AiEmbeddingClient {

	static final int EMBEDDING_DIMENSIONS = 768;

	private final AiServiceHttp ai;

	private final Duration timeout;

	public AiEmbeddingClient(AiServiceHttp ai, @Value("${app.ai.embedding.timeout:5s}") Duration timeout) {
		this.ai = ai;
		this.timeout = AiServiceHttp.positive(timeout, "AI embedding timeout");
	}

	public boolean isEnabled() {
		return ai.isEnabled();
	}

	public Optional<List<Double>> embedDocument(String text) {
		return embed(text, "document");
	}

	public Optional<List<Double>> embedQuery(String text) {
		return embed(text, "query");
	}

	/** Empty when AI is off or gives no valid vector, so the incident is embedded again later. */
	private Optional<List<Double>> embed(String text, String kind) {
		if (!isEnabled()) {
			return Optional.empty();
		}
		try {
			EmbeddingResponse result = ai.post("embed", new EmbeddingRequest(text, kind), EmbeddingResponse.class, timeout);
			if (!isValidEmbedding(result)) {
				log.warn("AI service returned an invalid {} embedding", kind);
				return Optional.empty();
			}
			return Optional.of(result.embedding());
		}
		catch (AiServiceException e) {
			return Optional.empty();
		}
	}

	private static boolean isValidEmbedding(EmbeddingResponse response) {
		return response != null
				&& response.embedding() != null
				&& response.embedding().size() == EMBEDDING_DIMENSIONS
				&& response.embedding().stream().allMatch(value -> value != null
						&& Double.isFinite(value)
						&& Math.abs(value) <= Float.MAX_VALUE);
	}

	private record EmbeddingRequest(String text, String kind) {
	}

	private record EmbeddingResponse(List<Double> embedding, String model) {
	}
}
