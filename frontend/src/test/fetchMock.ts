import { vi } from 'vitest'

type Route = { status?: number; body: unknown }
type Handler = Route | Response | ((init: RequestInit | undefined) => Route | Response | Promise<Route | Response>)

/**
 * Stubs fetch with responses keyed by "METHOD /api/path"; returns the mock so tests can inspect calls. A key
 * with its query string wins; a key without one also answers that path with any query (such as a time window).
 */
export function mockFetch(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`
    const handler = routes[key] ?? routes[key.split('?')[0]]
    if (!handler) return new Response(JSON.stringify({ status: 404, message: `No mock for ${key}` }), { status: 404 })
    // A handler may return a promise, so a test can keep a request waiting.
    const route = await (typeof handler === 'function' ? handler(init) : handler)
    if (route instanceof Response) return route
    // A 204 must have no body, or the Response constructor throws.
    if (route.status === 204) return new Response(null, { status: 204 })
    return new Response(JSON.stringify(route.body), {
      status: route.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export const payments = {
  id: 1,
  version: 0,
  name: 'Payments',
  description: 'Card and wallet payments',
  owner: { id: 1, displayName: 'Dev Admin' },
  criticality: 'CRITICAL',
  targets: {
    SEV1: { responseMinutes: 15, resolutionMinutes: 240 },
    SEV2: { responseMinutes: 60, resolutionMinutes: 480 },
    SEV3: { responseMinutes: 240, resolutionMinutes: 2880 },
    SEV4: { responseMinutes: 1440, resolutionMinutes: 10080 },
  },
  createdAt: '2026-10-12T10:00:00Z',
  updatedAt: '2026-10-12T10:00:00Z',
}

export const defaultTargets = {
  SEV1: { responseMinutes: 15, resolutionMinutes: null },
  SEV2: { responseMinutes: 60, resolutionMinutes: null },
  SEV3: { responseMinutes: 240, resolutionMinutes: null },
  SEV4: { responseMinutes: 1440, resolutionMinutes: null },
}

export const users = [
  { id: 1, email: 'admin@settle.local', displayName: 'Dev Admin', role: 'ADMIN', enabled: true },
  { id: 2, email: 'engineer@settle.local', displayName: 'Dev Engineer', role: 'ENGINEER', enabled: true },
]

// GET /api/members: what Admins and Engineers see when they pick someone (enabled members, by name).
export const members = [
  { id: 1, displayName: 'Dev Admin' },
  { id: 2, displayName: 'Dev Engineer' },
  { id: 4, displayName: 'Dev Responder' },
]

// The org every signed-in test user belongs to; GET /api/auth/me returns { user, org }.
export const devOrg = { id: 1, name: 'Dev org', slug: 'dev-org' }
