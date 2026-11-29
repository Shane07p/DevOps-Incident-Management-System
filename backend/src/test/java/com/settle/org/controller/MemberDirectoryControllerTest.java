package com.settle.org.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.settle.auth.entity.AppUser;
import com.settle.auth.entity.Role;
import com.settle.org.repository.MembershipRepository;
import com.settle.support.IntegrationTest;
import com.settle.support.TestAccounts;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

/** The people an Engineer can hand an incident, an incident role, or a follow-up to. */
@IntegrationTest
class MemberDirectoryControllerTest {

	@Autowired
	private TestAccounts accounts;

	@Autowired
	private MembershipRepository memberships;

	@Autowired
	private MockMvc mvc;

	@Test
	@DisplayName("An Engineer sees the org's enabled members by name, in name order, with no email or role")
	void engineerSeesEnabledMembersByName() throws Exception {
		AppUser zoe = accounts.create("zoe@directory.test", Role.ENGINEER);
		AppUser amy = accounts.create("amy@directory.test", Role.VIEWER);
		AppUser gone = accounts.create("gone@directory.test", Role.ENGINEER);
		accounts.membership(gone).disable();
		memberships.flush();
		accounts.create("engineer@directory.test", Role.ENGINEER);

		String body = mvc.perform(get("/api/members")
						.header(HttpHeaders.AUTHORIZATION, "Bearer " + accounts.token("engineer@directory.test")))
				.andExpect(status().isOk())
				.andReturn().getResponse().getContentAsString();

		List<Map<String, Object>> members = JsonPath.read(body, "$");
		assertThat(members).allSatisfy(member -> assertThat(member).containsOnlyKeys("id", "displayName"));
		List<Long> ids = members.stream().map(member -> ((Number) member.get("id")).longValue()).toList();
		assertThat(ids).contains(zoe.getId(), amy.getId()).doesNotContain(gone.getId());
		List<String> names = members.stream().map(member -> (String) member.get("displayName")).toList();
		assertThat(names).isSortedAccordingTo(String.CASE_INSENSITIVE_ORDER);
	}
}
