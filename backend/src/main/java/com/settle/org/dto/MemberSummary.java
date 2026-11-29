package com.settle.org.dto;

import com.settle.org.entity.Membership;

/** A member as other members see them: enough to pick someone, nothing an Admin alone should see. */
public record MemberSummary(Long id, String displayName) {

	public static MemberSummary from(Membership membership) {
		return new MemberSummary(membership.getUser().getId(), membership.getUser().getDisplayName());
	}
}
