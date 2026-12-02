package com.settle.auth.service;

import com.settle.auth.entity.AppUser;
import com.settle.auth.repository.AppUserRepository;
import com.settle.auth.security.JwtUserConverter;
import com.settle.org.entity.Membership;
import com.settle.org.repository.MembershipRepository;
import java.util.Collection;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

/**
 * Used only by login, to check the password. Requests with a token go through {@link JwtUserConverter}.
 * An unknown email and a person with no enabled membership look the same: Spring answers both as a bad
 * password, so the 401 never says which.
 */
@Service
@RequiredArgsConstructor
class AppUserDetailsService implements UserDetailsService {

	private final AppUserRepository users;

	private final MembershipRepository memberships;

	@Override
	public UserDetails loadUserByUsername(String email) {
		AppUser user = users.findByEmail(email).orElseThrow(() -> new UsernameNotFoundException("Unknown user"));
		Membership membership = memberships.findFirstByUserIdAndEnabledTrue(user.getId())
				.orElseThrow(() -> new UsernameNotFoundException("No active membership"));
		// A Google-only account has no password; a random one makes every password attempt fail.
		String password = user.getPasswordHash() == null ? "{noop}" + UUID.randomUUID() : user.getPasswordHash();
		return new CheckedUser(user.getEmail(), password,
				List.of(new SimpleGrantedAuthority("ROLE_" + membership.getRole().name())), user.getTokenVersion());
	}

	/**
	 * The person as their password was checked, with the token version at that moment, so the token issued next
	 * can't belong to a version that a password change or a sign-out created in between (D51).
	 */
	static final class CheckedUser extends User {

		private final int tokenVersion;

		CheckedUser(String email, String password, Collection<? extends GrantedAuthority> authorities, int tokenVersion) {
			super(email, password, authorities);
			this.tokenVersion = tokenVersion;
		}

		int tokenVersion() {
			return tokenVersion;
		}
	}

}
