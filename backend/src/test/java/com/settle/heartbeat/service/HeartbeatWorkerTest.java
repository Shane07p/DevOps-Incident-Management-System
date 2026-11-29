package com.settle.heartbeat.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.settle.heartbeat.repository.DueHeartbeat;
import com.settle.heartbeat.repository.HeartbeatRepository;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class HeartbeatWorkerTest {

	private static final Instant NOW = Instant.parse("2026-11-28T10:00:00Z");

	@Test
	@DisplayName("A heartbeat changed during its check, one that fails, or one already handled does not stop the others")
	void oneFailingHeartbeatDoesNotStopTheOthers() {
		HeartbeatRepository heartbeats = mock(HeartbeatRepository.class);
		HeartbeatRecorder recorder = mock(HeartbeatRecorder.class);
		DueHeartbeat changed = new DueHeartbeat(1L, 10L, 0L, NOW);
		DueHeartbeat broken = new DueHeartbeat(2L, 10L, 0L, NOW);
		DueHeartbeat handled = new DueHeartbeat(3L, 10L, 0L, NOW);
		DueHeartbeat missed = new DueHeartbeat(4L, 11L, 0L, NOW);
		when(heartbeats.findOverdue(NOW)).thenReturn(List.of(changed, broken, handled, missed));
		when(recorder.recordOverdue(eq(changed), eq(NOW))).thenThrow(new OptimisticLockingFailureException("changed"));
		when(recorder.recordOverdue(eq(broken), eq(NOW))).thenThrow(new IllegalStateException("database down"));
		when(recorder.recordOverdue(eq(handled), eq(NOW))).thenReturn(false);
		when(recorder.recordOverdue(eq(missed), eq(NOW))).thenReturn(true);

		int recorded = new HeartbeatWorker(heartbeats, recorder, Clock.fixed(NOW, ZoneOffset.UTC)).runOnce(NOW);

		assertThat(recorded).isEqualTo(1);
	}
}
