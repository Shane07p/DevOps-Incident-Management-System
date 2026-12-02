package com.settle.auth.service;

import com.settle.audit.entity.AuditAction;
import com.settle.audit.entity.AuditItemType;
import com.settle.audit.service.AuditService;
import com.settle.auth.dto.LoginResponse;
import com.settle.auth.dto.ProfileResponse;
import com.settle.auth.entity.AppUser;
import com.settle.auth.entity.OAuthProvider;
import com.settle.auth.repository.AppUserRepository;
import com.settle.auth.repository.UserIdentityRepository;
import com.settle.common.error.ConflictException;
import com.settle.common.error.FieldValidationException;
import com.settle.common.error.NotFoundException;
import com.settle.common.ratelimit.RateLimitService;
import com.settle.org.entity.Membership;
import com.settle.org.repository.MembershipRepository;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * A person's own name and password (FR-01.7, D51). The email stays fixed: it is how they sign in, and changing it
 * needs a verification email. Both changes are audited in the org the person is signed in to.
 */
@Service
@RequiredArgsConstructor
public class ProfileService {

	private final MembershipRepository memberships;

	private final AppUserRepository users;

	private final UserIdentityRepository identities;

	private final PasswordEncoder passwordEncoder;

	private final RateLimitService rateLimitService;

	private final AuditService auditService;

	private final AuthService authService;

	@Transactional(readOnly = true)
	public ProfileResponse profile(long userId, long orgId) {
		return toResponse(member(userId, orgId).getUser());
	}

	@Transactional
	public ProfileResponse rename(long userId, long orgId, String displayName) {
		AppUser user = member(userId, orgId).getUser();
		String name = displayName.strip();
		auditService.record(user, AuditAction.USER_RENAMED, AuditItemType.USER, userId,
				"Changed their name from " + user.getDisplayName() + " to " + name);
		users.rename(userId, name);
		return toResponse(member(userId, orgId).getUser());
	}

	/**
	 * Checks the current password, stores the new one, and ends every session the person has, this one included;
	 * the returned token is the one this browser carries on with. Personal access tokens keep working (D51).
	 */
	@Transactional
	public LoginResponse changePassword(long userId, long orgId, String currentPassword, String newPassword, String clientIp) {
		AppUser user = member(userId, orgId).getUser();
		// The sign-in bucket: a stolen session guesses the password here no faster than on the login form.
		rateLimitService.checkLogin(clientIp, user.getEmail());
		String currentHash = user.getPasswordHash();
		if (currentHash == null) {
			throw new ConflictException("You sign in with Google or GitHub, so there is no password to change");
		}
		if (!passwordEncoder.matches(currentPassword, currentHash)) {
			throw new FieldValidationException("currentPassword", "That isn't your current password");
		}
		if (passwordEncoder.matches(newPassword, currentHash)) {
			throw new FieldValidationException("newPassword", "Choose a password different from your current one");
		}
		auditService.record(user, AuditAction.PASSWORD_CHANGED, AuditItemType.USER, userId, "Changed their password");
		if (users.changePassword(userId, currentHash, passwordEncoder.encode(newPassword)) == 0) {
			throw new ConflictException("Your password was just changed somewhere else; sign in again");
		}
		return authService.issueToken(member(userId, orgId));
	}

	private Membership member(long userId, long orgId) {
		return memberships.findByUserIdAndOrgId(userId, orgId)
				.orElseThrow(() -> new NotFoundException("User " + userId + " not found"));
	}

	private ProfileResponse toResponse(AppUser user) {
		List<String> providers = identities.findProvidersOf(user.getId()).stream().map(OAuthProvider::registrationId).toList();
		return new ProfileResponse(user.getId(), user.getEmail(), user.getDisplayName(), user.getPasswordHash() != null, providers);
	}

}
