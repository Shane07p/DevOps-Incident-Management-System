package com.settle.auth;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.settle.support.IntegrationTest;
import com.settle.support.TestAccounts;
import com.settle.support.TestOrgs;
import com.settle.support.TestOrgs.SignedUp;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.core.Authentication;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * A sign-in checks the password, then reads the person again to issue the token. A password change (or any other
 * revocation) that commits in between must not hand out a token for the new token version (D51, review of #315).
 * Outside the test transaction, so each read sees what was committed, as in production (open-in-view is off).
 */
@IntegrationTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class LoginPasswordRaceTest {

	@Autowired
	private TestOrgs orgs;

	@Autowired
	private MockMvc mvc;

	@Autowired
	private JdbcTemplate jdbc;

	@MockitoSpyBean
	private AuthenticationManager authenticationManager;

	private SignedUp org;

	@AfterEach
	void cleanUp() {
		if (org != null) {
			orgs.delete(org.orgId());
		}
	}

	@Test
	@DisplayName("TC-FR-01.7g: A password changed between the check and the token ends the sign-in")
	void aRevocationBetweenTheCheckAndTheTokenEndsTheSignIn() throws Exception {
		String email = "login-race-" + System.currentTimeMillis() + "@race.test";
		org = orgs.signUp(email, "Login Race");
		doAnswer(invocation -> {
			Authentication checked = (Authentication) invocation.callRealMethod();
			// Another request changes the password, ending every session, just after this one was checked.
			jdbc.update("UPDATE app_user SET token_version = token_version + 1 WHERE lower(email) = lower(?)", email);
			return checked;
		}).when(authenticationManager).authenticate(any());

		mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
						.content("{\"email\":\"%s\",\"password\":\"%s\"}".formatted(email, TestAccounts.PASSWORD)))
				.andExpect(status().isUnauthorized());
	}
}
