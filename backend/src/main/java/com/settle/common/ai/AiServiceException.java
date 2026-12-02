package com.settle.common.ai;

/**
 * An ai-service call that gave no usable answer. The message completes "The AI … service " ("timed out",
 * "is unavailable right now"), so a client can pass it on in its own words. Checked, so every client decides
 * what a failure means for it.
 */
public class AiServiceException extends Exception {

	public AiServiceException(String reason) {
		super(reason);
	}

	public AiServiceException(String reason, Throwable cause) {
		super(reason, cause);
	}
}
