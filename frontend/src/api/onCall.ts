import { z } from 'zod'
import { apiFetch } from './client'

const timestamp = z.iso.datetime({ offset: true })

export const shiftSchema = z.object({
  id: z.number(),
  responderId: z.number(),
  responderName: z.string(),
  startTime: timestamp,
  endTime: timestamp,
})

export type Shift = z.infer<typeof shiftSchema>

export const onCallScheduleSchema = z.object({
  serviceId: z.number(),
  // Null until an Admin saves the schedule for the first time.
  fallbackContactId: z.number().nullable(),
  fallbackContactName: z.string().nullable(),
  shifts: z.array(shiftSchema),
  // Moves on every save that changes the schedule; a save from an older copy is refused with 409 (#296).
  version: z.number(),
})

export type OnCallSchedule = z.infer<typeof onCallScheduleSchema>

export interface ShiftRequest {
  responderId: number
  startTime: string
  endTime: string
}

/** The body of PUT /api/services/{id}/on-call. It replaces every shift, so send the whole list. */
export interface OnCallScheduleRequest {
  fallbackContactId: number
  shifts: ShiftRequest[]
  /** The version of the schedule this change was made from. */
  expectedVersion: number
}

/** Every role may read a service's schedule. */
export function getOnCall(serviceId: number) {
  return apiFetch(`/services/${serviceId}/on-call`, onCallScheduleSchema)
}

/** Admins only. The server rejects overlapping shifts on the field `shifts`, and a stale `expectedVersion` with 409. */
export function updateOnCall(serviceId: number, schedule: OnCallScheduleRequest) {
  return apiFetch(`/services/${serviceId}/on-call`, onCallScheduleSchema, { method: 'PUT', body: schedule })
}
