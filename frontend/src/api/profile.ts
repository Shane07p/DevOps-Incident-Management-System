import { z } from 'zod'
import { apiFetch } from './client'
import { loginResponseSchema } from './schemas'

// The signed-in person's own profile (FR-01.7, D51).
export const profileSchema = z.object({
  id: z.number(),
  email: z.string(),
  displayName: z.string(),
  // False for an account that signs in only with Google or GitHub.
  hasPassword: z.boolean(),
  // Linked sign-in providers: "google", "github".
  providers: z.array(z.string()),
})
export type Profile = z.infer<typeof profileSchema>

export function fetchProfile() {
  return apiFetch('/me/profile', profileSchema)
}

export function renameProfile(displayName: string) {
  return apiFetch('/me/profile', profileSchema, { method: 'PATCH', body: { displayName } })
}

/** Every session ends, this one included; the answer carries the token this tab goes on with. */
export function changePassword(currentPassword: string, newPassword: string) {
  return apiFetch('/me/password', loginResponseSchema, { method: 'PUT', body: { currentPassword, newPassword } })
}
