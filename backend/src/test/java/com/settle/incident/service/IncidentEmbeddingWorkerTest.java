package com.settle.incident.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.settle.common.tenancy.OrgContext;
import java.time.Clock;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

class IncidentEmbeddingWorkerTest {

	@Test
	@DisplayName("The retry runs across every org")
	void retryRunsAsRoot() {
		IncidentEmbeddingService service = mock(IncidentEmbeddingService.class);
		AtomicLong org = new AtomicLong(Long.MIN_VALUE);
		when(service.retryPendingEmbeddings()).thenAnswer(call -> {
			org.set(OrgContext.current());
			return 0;
		});

		new IncidentEmbeddingWorker(service).retryPendingEmbeddings();

		assertThat(org.get()).isEqualTo(OrgContext.ROOT);
	}

	@Test
	@DisplayName("With embeddings switched off, nothing is claimed or sent")
	void disabledClientDoesNothing() {
		AiEmbeddingClient client = mock(AiEmbeddingClient.class);
		JdbcTemplate jdbc = mock(JdbcTemplate.class);
		TransactionTemplate transactions = mock(TransactionTemplate.class);

		int done = new IncidentEmbeddingService(client, jdbc, Clock.systemUTC(), transactions).retryPendingEmbeddings();

		assertThat(done).isZero();
		verifyNoInteractions(jdbc, transactions);
	}
}
