package com.settle.auth.dto;

import com.settle.common.validation.MaxBytes;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/** The current password, to prove it is really the person, and the new one under the sign-up rules. */
public record ChangePasswordRequest(
		@NotBlank(message = "Your current password is required")
		@Size(max = 72, message = "Password is at most 72 characters") String currentPassword,
		@NotBlank(message = "Password is required")
		@Size(min = 8, max = 72, message = "Password must be between 8 and 72 characters")
		@MaxBytes(value = 72, message = "Password must be at most 72 bytes; letters such as é count as two") String newPassword) {
}
