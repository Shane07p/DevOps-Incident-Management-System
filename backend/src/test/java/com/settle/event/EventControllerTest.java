package com.settle.event;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import com.settle.common.error.UnauthorizedException;
import com.settle.common.tenancy.OrgContext;
import com.settle.event.controller.EventController;
import com.settle.event.service.EventStreamService;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

class EventControllerTest {

	@Test
	void aRequestWithNoOrgOpensNoStream() {
		EventStreamService streams = mock(EventStreamService.class);
		Jwt jwt = Jwt.withTokenValue("t").header("alg", "none").subject("7").claim("tv", 0L).build();
		OrgContext.clear();

		assertThatThrownBy(() -> new EventController(streams).streamEvents(jwt)).isInstanceOf(UnauthorizedException.class);
		verifyNoInteractions(streams);
	}
}
