package com.settle.auth.controller;

import com.settle.auth.dto.ChangePasswordRequest;
import com.settle.auth.dto.LoginResponse;
import com.settle.auth.dto.ProfileResponse;
import com.settle.auth.dto.UpdateProfileRequest;
import com.settle.auth.security.JwtUserConverter;
import com.settle.auth.service.ProfileService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Every role manages their own profile (FR-01.7, D51); a personal access token may read it but not change it. */
@RestController
@RequestMapping("/api/me")
@Tag(name = "Profile", description = "Your own name and password")
@RequiredArgsConstructor
class ProfileController {

	private final ProfileService profiles;

	@GetMapping("/profile")
	@Operation(summary = "Your name, email, and how you sign in")
	ProfileResponse profile(@AuthenticationPrincipal Jwt jwt) {
		return profiles.profile(userId(jwt), orgId(jwt));
	}

	@PatchMapping("/profile")
	@Operation(summary = "Change your name")
	ProfileResponse rename(@Valid @RequestBody UpdateProfileRequest request, @AuthenticationPrincipal Jwt jwt) {
		requireNormalLogin(jwt);
		return profiles.rename(userId(jwt), orgId(jwt), request.displayName());
	}

	@PutMapping("/password")
	@Operation(summary = "Change your password: every session ends, and this one gets a new token")
	LoginResponse changePassword(@Valid @RequestBody ChangePasswordRequest request, @AuthenticationPrincipal Jwt jwt,
			HttpServletRequest servletRequest) {
		requireNormalLogin(jwt);
		return profiles.changePassword(userId(jwt), orgId(jwt), request.currentPassword(), request.newPassword(),
				servletRequest.getRemoteAddr());
	}

	// A token handed to a script or an AI assistant must not be able to take the account over.
	private static void requireNormalLogin(Jwt jwt) {
		if (Boolean.TRUE.equals(jwt.getClaim("pat"))) {
			throw new AccessDeniedException("Personal access tokens cannot change the profile");
		}
	}

	private static long userId(Jwt jwt) {
		return Long.parseLong(jwt.getSubject());
	}

	private static long orgId(Jwt jwt) {
		return ((Number) jwt.getClaim(JwtUserConverter.ORG)).longValue();
	}

}
