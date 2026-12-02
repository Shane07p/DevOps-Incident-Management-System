package com.settle.auth.dto;

import java.util.List;

/**
 * The signed-in person as they see themselves (D51). {@code hasPassword} is false for an account that signs
 * in only with Google or GitHub; {@code providers} names the linked ones ("google", "github").
 */
public record ProfileResponse(Long id, String email, String displayName, boolean hasPassword, List<String> providers) {
}
