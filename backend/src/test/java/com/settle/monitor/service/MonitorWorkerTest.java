package com.settle.monitor.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.settle.monitor.repository.DueMonitor;
import com.settle.monitor.repository.UptimeMonitorRepository;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class MonitorWorkerTest {

	private static final Instant NOW = Instant.parse("2026-11-28T10:00:00Z");

	@Test
	@DisplayName("A monitor edited during its check, or one whose result fails to save, does not stop the others")
	void oneFailingMonitorDoesNotStopTheOthers() {
		UptimeMonitorRepository monitors = mock(UptimeMonitorRepository.class);
		HttpProbe probe = mock(HttpProbe.class);
		MonitorCheckRecorder recorder = mock(MonitorCheckRecorder.class);
		DueMonitor edited = new DueMonitor(1L, 10L, 0L, "https://a.example", 200);
		DueMonitor broken = new DueMonitor(2L, 10L, 0L, "https://b.example", 200);
		DueMonitor fine = new DueMonitor(3L, 11L, 0L, "https://c.example", 200);
		when(monitors.findDue(NOW)).thenReturn(List.of(edited, broken, fine));
		when(probe.probe(any(), eq(200))).thenReturn(ProbeOutcome.passed(200, 5L));
		when(recorder.record(eq(edited), any(), eq(NOW))).thenThrow(new OptimisticLockingFailureException("edited"));
		when(recorder.record(eq(broken), any(), eq(NOW))).thenThrow(new IllegalStateException("database down"));
		when(recorder.record(eq(fine), any(), eq(NOW))).thenReturn(true);

		int recorded = new MonitorWorker(monitors, probe, recorder, Clock.fixed(NOW, ZoneOffset.UTC)).runOnce(NOW);

		assertThat(recorded).isEqualTo(1);
		verify(probe).probe("https://c.example", 200);
	}
}
