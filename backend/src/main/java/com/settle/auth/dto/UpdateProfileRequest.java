package com.settle.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/** A new name for the signed-in person; the same rules as at sign-up. */
public record UpdateProfileRequest(
		@NotBlank(message = "Your name is required") @Size(max = 100, message = "Your name is at most 100 characters") String displayName) {
}
