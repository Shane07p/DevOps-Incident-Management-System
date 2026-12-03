import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { z } from 'zod'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiFetch } from '@/api/client'
import { clearToken, readToken, writeToken } from '@/api/token'
import { AuthProvider, useAuth } from '@/auth/AuthProvider'
import { devOrg, mockFetch, users } from '@/test/fetchMock'
import { ProfilePage } from './ProfilePage'

// Signed in as Dev Admin.
const me = users[0]
const signedIn = { 'GET /api/auth/me': { body: { user: me, org: devOrg } } }
const profile = { id: me.id, email: me.email, displayName: me.displayName, hasPassword: true, providers: [] }
const passwordChanged = { token: 'new-token', expiresAt: '2026-12-02T10:00:00Z', user: me, org: devOrg }

// The name the rest of the app shows, as the account menu does.
function SignedInName() {
  const { user, status } = useAuth()
  return (
    <>
      <output aria-label="Signed in as">{user?.displayName}</output>
      <output aria-label="Session">{status}</output>
    </>
  )
}

function renderProfile() {
  writeToken('old-token')
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AuthProvider>
          <SignedInName />
          <ProfilePage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const callsWith = (fetchMock: ReturnType<typeof mockFetch>, method: string) =>
  fetchMock.mock.calls.filter(([, init]) => init?.method === method)

const bodyOf = (fetchMock: ReturnType<typeof mockFetch>, method: string) =>
  JSON.parse(String(callsWith(fetchMock, method)[0]?.[1]?.body))

async function fillPassword(current: string, next: string) {
  await userEvent.type(await screen.findByLabelText('Current password'), current)
  await userEvent.type(screen.getByLabelText('New password'), next)
  await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
}

afterEach(() => {
  clearToken()
  vi.unstubAllGlobals()
})

describe('ProfilePage', () => {
  // TC-FR-01.7b
  it('saves a new name and shows it across the app at once', async () => {
    const fetchMock = mockFetch({
      ...signedIn,
      'GET /api/me/profile': { body: profile },
      'PATCH /api/me/profile': { body: { ...profile, displayName: 'Asha Rao' } },
    })
    renderProfile()

    const name = await screen.findByLabelText('Name')
    expect(name).toHaveValue('Dev Admin')
    expect(screen.getByText('admin@settle.local')).toBeInTheDocument()
    await userEvent.clear(name)
    await userEvent.type(name, 'Asha Rao')
    await userEvent.click(screen.getByRole('button', { name: 'Save name' }))

    await waitFor(() => expect(screen.getByLabelText('Signed in as')).toHaveTextContent('Asha Rao'))
    expect(bodyOf(fetchMock, 'PATCH')).toEqual({ displayName: 'Asha Rao' })
  })

  // TC-FR-01.7c
  it('refuses a blank name without asking the server', async () => {
    const fetchMock = mockFetch({ ...signedIn, 'GET /api/me/profile': { body: profile } })
    renderProfile()

    await userEvent.clear(await screen.findByLabelText('Name'))
    await userEvent.click(screen.getByRole('button', { name: 'Save name' }))

    expect(await screen.findByText('Write your name as your team knows it.')).toBeInTheDocument()
    expect(callsWith(fetchMock, 'PATCH')).toHaveLength(0)
  })

  // TC-FR-01.7d
  it('changes the password and carries on with the new token', async () => {
    const fetchMock = mockFetch({
      ...signedIn,
      'GET /api/me/profile': { body: profile },
      'PUT /api/me/password': { body: passwordChanged },
    })
    renderProfile()

    await fillPassword('DevPassw0rd!', 'Fresh-Passw0rd-42')

    await waitFor(() => expect(readToken()).toBe('new-token'))
    expect(bodyOf(fetchMock, 'PUT')).toEqual({ currentPassword: 'DevPassw0rd!', newPassword: 'Fresh-Passw0rd-42' })
    await waitFor(() => expect(screen.getByLabelText('Current password')).toHaveValue(''))
  })

  // The server ends every old session before this tab gets its new token; a request answered in between with 401
  // must not sign this tab out (review of #315).
  it('keeps this tab signed in when another request gets 401 while the password changes', async () => {
    let finish: (response: Response) => void = () => undefined
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const key = `${init?.method ?? 'GET'} ${String(input)}`
      const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
      if (key === 'GET /api/auth/me') return json({ user: me, org: devOrg })
      if (key === 'GET /api/me/profile') return json(profile)
      if (key === 'PUT /api/me/password') return new Promise<Response>((resolve) => { finish = resolve })
      return json({ status: 401, message: 'Token revoked' }, 401)
    }))
    renderProfile()
    await waitFor(() => expect(screen.getByLabelText('Session')).toHaveTextContent('authenticated'))

    await fillPassword('DevPassw0rd!', 'Fresh-Passw0rd-42')
    await apiFetch('/notifications', z.unknown()).catch(() => undefined)
    finish(new Response(JSON.stringify(passwordChanged), { status: 200, headers: { 'Content-Type': 'application/json' } }))

    await waitFor(() => expect(readToken()).toBe('new-token'))
    expect(screen.getByLabelText('Session')).toHaveTextContent('authenticated')
    expect(screen.getByLabelText('Signed in as')).toHaveTextContent('Dev Admin')
  })

  // TC-FR-01.7e
  it('shows a wrong current password under its field and keeps the session', async () => {
    mockFetch({
      ...signedIn,
      'GET /api/me/profile': { body: profile },
      'PUT /api/me/password': {
        status: 400,
        body: { status: 400, message: 'Validation failed', errors: { currentPassword: "That isn't your current password" } },
      },
    })
    renderProfile()

    await fillPassword('not-my-password', 'Fresh-Passw0rd-42')

    expect(await screen.findByText("That isn't your current password")).toBeInTheDocument()
    expect(readToken()).toBe('old-token')
  })

  it('checks the new password length before sending it', async () => {
    const fetchMock = mockFetch({ ...signedIn, 'GET /api/me/profile': { body: profile } })
    renderProfile()

    await fillPassword('DevPassw0rd!', 'short')

    expect(await screen.findByText('Use 8 or more characters.')).toBeInTheDocument()
    expect(callsWith(fetchMock, 'PUT')).toHaveLength(0)
  })

  it('offers no password form to an account that signs in with Google', async () => {
    mockFetch({ ...signedIn, 'GET /api/me/profile': { body: { ...profile, hasPassword: false, providers: ['google'] } } })
    renderProfile()

    expect(await screen.findByText(/You sign in with Google, which looks after your password/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Current password')).not.toBeInTheDocument()
  })

  it('puts a refused name under its field, and says when Settle cannot be reached', async () => {
    let calls = 0
    mockFetch({
      ...signedIn,
      'GET /api/me/profile': { body: profile },
      'PATCH /api/me/profile': () =>
        ++calls === 1
          ? { status: 400, body: { status: 400, message: 'Validation failed', errors: { displayName: 'Use at most 100 characters.' } } }
          : { status: 503, body: { status: 503, message: 'Restarting' } },
    })
    renderProfile()

    await userEvent.type(await screen.findByLabelText('Name'), ' Rao')
    await userEvent.click(screen.getByRole('button', { name: 'Save name' }))
    expect(await screen.findByText('Use at most 100 characters.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Save name' }))
    expect(await screen.findByText('Settle could not be reached. Try again in a moment.')).toBeInTheDocument()
  })

  it('shows the wait after too many wrong guesses, and when Settle cannot be reached', async () => {
    let calls = 0
    mockFetch({
      ...signedIn,
      'GET /api/me/profile': { body: profile },
      'PUT /api/me/password': () =>
        ++calls === 1
          ? { status: 429, body: { status: 429, message: 'Too many tries. Try again in 5 minutes.' } }
          : { status: 500, body: { status: 500, message: 'Internal error' } },
    })
    renderProfile()

    await fillPassword('DevPassw0rd!', 'Fresh-Passw0rd-42')
    expect(await screen.findByText('Too many tries. Try again in 5 minutes.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByText('Settle could not be reached. Try again in a moment.')).toBeInTheDocument()
  })

  it('names the other ways a person with a password can sign in', async () => {
    mockFetch({ ...signedIn, 'GET /api/me/profile': { body: { ...profile, providers: ['github'] } } })
    renderProfile()
    expect(await screen.findByText('You sign in with your email and password, or with GitHub.')).toBeInTheDocument()
  })

  it('shows a failed load, and Try again loads the profile', async () => {
    let calls = 0
    mockFetch({
      ...signedIn,
      'GET /api/me/profile': () => (++calls === 1 ? { status: 500, body: { status: 500, message: 'The profile is unavailable' } } : { body: profile }),
    })
    renderProfile()

    expect(await screen.findByText('The profile is unavailable')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByLabelText('Name')).toHaveValue('Dev Admin')
  })
})
