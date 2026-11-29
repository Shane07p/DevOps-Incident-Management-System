package com.settle.org.controller;

import com.settle.org.dto.MemberSummary;
import com.settle.org.service.OrgMembers;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Who an incident, an incident role, or a follow-up can be handed to. Responders need the names; the full
 * member list with emails, roles and disabled accounts stays with the Admins ({@code GET /api/users}).
 */
@RestController
@RequestMapping("/api/members")
@Tag(name = "Members", description = "The org's enabled members, for Admins and Engineers to pick from")
@RequiredArgsConstructor
public class MemberDirectoryController {

	private final OrgMembers orgMembers;

	@GetMapping
	@Operation(summary = "List the org's enabled members by name: id and display name only")
	public List<MemberSummary> listMembers() {
		return orgMembers.directory();
	}
}
