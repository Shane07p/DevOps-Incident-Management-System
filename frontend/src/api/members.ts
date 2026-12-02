import { z } from 'zod'
import { apiFetch } from './client'

const memberSummarySchema = z.object({ id: z.number(), displayName: z.string() })

export type MemberSummary = z.infer<typeof memberSummarySchema>

/** The org's enabled members by name, for Admins and Engineers to hand an incident, a role or a follow-up to. */
export function listMembers() {
  return apiFetch('/members', z.array(memberSummarySchema))
}
