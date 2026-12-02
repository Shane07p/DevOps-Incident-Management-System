package com.settle.org.service;

import com.settle.common.tenancy.OrgContext;
import com.settle.org.dto.MemberSummary;
import com.settle.org.entity.Membership;
import com.settle.org.repository.MembershipRepository;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * People in the current org. Users are global and {@code @TenantId} does not filter them (D48), so a user
 * id that arrives in a request (an owner, a responder, a fallback contact) is looked up here: someone in
 * another org is not found, exactly like an id that does not exist.
 */
@Service
@RequiredArgsConstructor
public class OrgMembers {

	private final MembershipRepository memberships;

	public Optional<Membership> find(long userId) {
		return memberships.findByUserIdAndOrgId(userId, OrgContext.current());
	}

	/** The org's enabled members, by display name: the people someone can be handed work to. */
	@Transactional(readOnly = true)
	public List<MemberSummary> directory() {
		return memberships.findAllByOrgIdAndEnabledTrue(OrgContext.current()).stream()
				.map(MemberSummary::from)
				.sorted(Comparator.comparing(MemberSummary::displayName, String.CASE_INSENSITIVE_ORDER)
						.thenComparing(MemberSummary::id))
				.toList();
	}

}
