package com.settle.auth.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.settle.audit.entity.AuditAction;
import com.settle.audit.entity.AuditEntry;
import com.settle.audit.repository.AuditEntryRepository;
import com.settle.auth.dto.CreatePersonalAccessTokenRequest;
import com.settle.auth.entity.AppUser;
import com.settle.auth.entity.OAuthProvider;
import com.settle.auth.entity.Role;
import com.settle.auth.entity.UserIdentity;
import com.settle.auth.repository.UserIdentityRepository;
import com.settle.auth.service.AuthService;
import com.settle.auth.service.PersonalAccessTokenService;
import com.settle.support.IntegrationTest;
import com.settle.support.TestAccounts;
import java.time.Clock;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/** A person's own profile: their name and their password (FR-01.7, D51). */
@IntegrationTest
@ExtendWith(OutputCaptureExtension.class)
class ProfileControllerTest {

	private static final String PASSWORD = TestAccounts.PASSWORD;
	private static final String NEW_PASSWORD = "Fresh-Passw0rd-42";

	@Autowired
	private MockMvc mvc;

	@Autowired
	private TestAccounts accounts;

	@Autowired
	private AuthService authService;

	@Autowired
	private PersonalAccessTokenService patService;

	@Autowired
	private UserIdentityRepository identities;

	@Autowired
	private AuditEntryRepository auditEntries;

	@Autowired
	private PasswordEncoder passwordEncoder;

	@Autowired
	private JdbcTemplate jdbc;

	@Autowired
	private Clock clock;

	@Test
	@DisplayName("TC-FR-01.7a: The profile shows the person's name, email and how they sign in")
	void profileShowsNameEmailAndSignInMethods() throws Exception {
		AppUser viewer = accounts.create("viewer@test.local", Role.VIEWER);

		mvc.perform(get("/api/me/profile").header(HttpHeaders.AUTHORIZATION, bearer(viewer)))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.id").value(viewer.getId()))
				.andExpect(jsonPath("$.email").value("viewer@test.local"))
				.andExpect(jsonPath("$.displayName").value(viewer.getDisplayName()))
				.andExpect(jsonPath("$.hasPassword").value(true))
				.andExpect(jsonPath("$.providers").isEmpty())
				.andExpect(jsonPath("$.passwordHash").doesNotExist());
	}

	@Test
	@DisplayName("TC-FR-01.7a: A Google-only account has no password and lists Google")
	void googleOnlyAccountHasNoPassword() throws Exception {
		AppUser google = accounts.save(new AppUser("google@test.local", "Google User", null, clock.instant()), Role.ENGINEER);
		identities.save(new UserIdentity(google, OAuthProvider.GOOGLE, "google-sub-1", "google@test.local", clock.instant()));

		mvc.perform(get("/api/me/profile").header(HttpHeaders.AUTHORIZATION, bearer(google)))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.hasPassword").value(false))
				.andExpect(jsonPath("$.providers[0]").value("google"));
	}

	@Test
	@DisplayName("TC-FR-01.7b: Any role can change their own name; it is trimmed, audited and shown at once")
	void renameChangesTheNameEverywhere() throws Exception {
		AppUser viewer = accounts.create("viewer@test.local", Role.VIEWER);
		String token = bearer(viewer);
		int tokenVersion = tokenVersion(viewer);

		rename(token, "  Asha Rao  ")
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.displayName").value("Asha Rao"));

		mvc.perform(get("/api/auth/me").header(HttpHeaders.AUTHORIZATION, token))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.user.displayName").value("Asha Rao"));
		// A rename leaves the token version alone, so it can never undo a revocation committed meanwhile.
		assertThat(tokenVersion(viewer)).isEqualTo(tokenVersion);
		assertThat(entriesFor(AuditAction.USER_RENAMED, viewer))
				.singleElement()
				.satisfies(entry -> assertThat(entry.getDetails()).contains("Asha Rao"));
	}

	@Test
	@DisplayName("TC-FR-01.7c: A blank or too long name is refused, naming the field")
	void blankOrLongNameIsRefused() throws Exception {
		AppUser engineer = accounts.create("engineer@test.local", Role.ENGINEER);
		String token = bearer(engineer);

		rename(token, "   ")
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.errors.displayName").value("Your name is required"));
		rename(token, "x".repeat(101))
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.errors.displayName").value("Your name is at most 100 characters"));
	}

	@Test
	@DisplayName("TC-FR-01.7d: Changing the password ends every other session and hands this one a new token")
	void changingThePasswordEndsOtherSessions(CapturedOutput output) throws Exception {
		AppUser engineer = accounts.create("engineer@test.local", Role.ENGINEER);
		String thisTab = bearer(engineer);
		String otherDevice = bearer(engineer);

		String body = changePassword(thisTab, PASSWORD, NEW_PASSWORD)
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.user.id").value(engineer.getId()))
				.andReturn().getResponse().getContentAsString();
		String fresh = "Bearer " + JsonPath.read(body, "$.token");

		me(thisTab).andExpect(status().isUnauthorized());
		me(otherDevice).andExpect(status().isUnauthorized());
		me(fresh).andExpect(status().isOk());
		login("engineer@test.local", PASSWORD).andExpect(status().isUnauthorized());
		login("engineer@test.local", NEW_PASSWORD).andExpect(status().isOk());
		assertThat(entriesFor(AuditAction.PASSWORD_CHANGED, engineer)).hasSize(1);
		assertThat(output.getAll()).doesNotContain(PASSWORD, NEW_PASSWORD);
	}

	@Test
	@DisplayName("TC-FR-01.7e: A wrong current password changes nothing")
	void wrongCurrentPasswordChangesNothing() throws Exception {
		AppUser engineer = accounts.create("engineer@test.local", Role.ENGINEER);
		String token = bearer(engineer);

		changePassword(token, "not-my-password", NEW_PASSWORD)
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.errors.currentPassword").value("That isn't your current password"));

		me(token).andExpect(status().isOk());
		login("engineer@test.local", PASSWORD).andExpect(status().isOk());
	}

	@Test
	@DisplayName("TC-FR-01.7e: The new password follows the sign-up rules and must differ from the current one")
	void newPasswordFollowsTheSignupRules() throws Exception {
		AppUser engineer = accounts.create("engineer@test.local", Role.ENGINEER);
		String token = bearer(engineer);

		changePassword(token, PASSWORD, "short")
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.errors.newPassword").value("Password must be between 8 and 72 characters"));
		changePassword(token, PASSWORD, PASSWORD)
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.errors.newPassword").value("Choose a password different from your current one"));
		changePassword(token, "", NEW_PASSWORD)
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.errors.currentPassword").value("Your current password is required"));
	}

	@Test
	@DisplayName("TC-FR-01.7e: An account that signs in with Google or GitHub has no password to change")
	void accountWithoutAPasswordCannotChangeOne() throws Exception {
		AppUser github = accounts.save(new AppUser("github@test.local", "GitHub User", null, clock.instant()), Role.ENGINEER);

		changePassword(bearer(github), PASSWORD, NEW_PASSWORD)
				.andExpect(status().isConflict())
				.andExpect(jsonPath("$.message").value("You sign in with Google or GitHub, so there is no password to change"));
	}

	@Test
	@DisplayName("TC-FR-01.7f: Guessing the current password is rate limited like sign-in")
	void guessingTheCurrentPasswordIsRateLimited() throws Exception {
		AppUser engineer = accounts.create("engineer@test.local", Role.ENGINEER);
		String token = bearer(engineer);

		for (int attempt = 0; attempt < 5; attempt++) {
			changePassword(token, "guess-" + attempt, NEW_PASSWORD).andExpect(status().isBadRequest());
		}
		changePassword(token, PASSWORD, NEW_PASSWORD).andExpect(status().isTooManyRequests());
		login("engineer@test.local", PASSWORD).andExpect(status().isTooManyRequests());
	}

	@Test
	@DisplayName("TC-FR-01.7f: A personal access token can read the profile but not change it")
	void personalAccessTokenCannotChangeTheProfile() throws Exception {
		AppUser engineer = accounts.create("engineer@test.local", Role.ENGINEER);
		String pat = "Bearer " + patService.createToken(new CreatePersonalAccessTokenRequest("assistant"), engineer.getId()).token();

		mvc.perform(get("/api/me/profile").header(HttpHeaders.AUTHORIZATION, pat)).andExpect(status().isOk());
		rename(pat, "Someone Else").andExpect(status().isForbidden());
		changePassword(pat, PASSWORD, NEW_PASSWORD).andExpect(status().isForbidden());
		login("engineer@test.local", PASSWORD).andExpect(status().isOk());
	}

	private String bearer(AppUser user) {
		return "Bearer " + authService.issueToken(accounts.membership(user)).token();
	}

	private int tokenVersion(AppUser user) {
		return jdbc.queryForObject("SELECT token_version FROM app_user WHERE id = ?", Integer.class, user.getId());
	}

	private List<AuditEntry> entriesFor(AuditAction action, AppUser user) {
		return auditEntries.findAll().stream()
				.filter(entry -> entry.getAction() == action && entry.getItemId() == user.getId())
				.toList();
	}

	private ResultActions me(String bearer) throws Exception {
		return mvc.perform(get("/api/auth/me").header(HttpHeaders.AUTHORIZATION, bearer));
	}

	private ResultActions rename(String bearer, String displayName) throws Exception {
		return mvc.perform(patch("/api/me/profile").header(HttpHeaders.AUTHORIZATION, bearer)
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"displayName\":\"%s\"}".formatted(displayName)));
	}

	private ResultActions changePassword(String bearer, String current, String next) throws Exception {
		return mvc.perform(put("/api/me/password").header(HttpHeaders.AUTHORIZATION, bearer)
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"currentPassword\":\"%s\",\"newPassword\":\"%s\"}".formatted(current, next)));
	}

	private ResultActions login(String email, String password) throws Exception {
		return mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
				.content("{\"email\":\"%s\",\"password\":\"%s\"}".formatted(email, password)));
	}
}
