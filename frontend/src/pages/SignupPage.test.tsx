import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { clearToken, readToken, writeToken } from '@/api/token'
import { AuthProvider } from '@/auth/AuthProvider'
import { ThemeProvider } from '@/components/theme/ThemeProvider'
import { TooltipProvider } from '@/components/ui/tooltip'
import { routes } from '@/router'
import { mockFetch } from '@/test/fetchMock'

const created = {
  token: 'new-token',
  expiresAt: '2026-11-03T11:00:00Z',
  user: { id: 1, email: 'ana@acme.test', displayName: 'Ana', role: 'ADMIN' },
  org: { id: 5, name: 'Acme', slug: 'acme' },
}

function renderSignup() {
  const router = createMemoryRouter(routes, { initialEntries: ['/signup'] })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <TooltipProvider>
            <RouterProvider router={router} />
          </TooltipProvider>
        </AuthProvider>
      </QueryClientProvider>
    </ThemeProvider>,
  )
  return router
}

async function fillForm(email = 'ana@acme.test') {
  await userEvent.type(await screen.findByLabelText('Work email'), email)
  await userEvent.type(screen.getByLabelText('Password'), 'DevPassw0rd!')
  await userEvent.type(screen.getByLabelText('Your name'), 'Ana')
  await userEvent.type(screen.getByLabelText('Organisation'), 'Acme')
}

const signupCalls = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.filter(([url, init]) => url === '/api/auth/signup' && init?.method === 'POST')

afterEach(() => {
  clearToken()
  vi.unstubAllGlobals()
})

describe('SignupPage', () => {
  // TC-FR-01.4g: sign-up creates the org and opens the app in it.
  it('creates the org and lands on Home in it', async () => {
    const fetchMock = mockFetch({ 'POST /api/auth/signup': { status: 201, body: created } })
    const router = renderSignup()

    await fillForm()
    await userEvent.click(screen.getByRole('button', { name: 'Create a workspace' }))

    const breadcrumb = await screen.findByRole('navigation', { name: 'Breadcrumb' }, { timeout: 3000 })
    expect(within(breadcrumb).getByText('Acme')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/home')
    expect(readToken()).toBe('new-token')
    const [[, init]] = signupCalls(fetchMock)
    expect(JSON.parse(String(init?.body))).toEqual({ email: 'ana@acme.test', password: 'DevPassw0rd!', displayName: 'Ana', orgName: 'Acme' })
  })

  it('shows a taken email next to the email field', async () => {
    mockFetch({ 'POST /api/auth/signup': { status: 409, body: { status: 409, message: 'An account with this email already exists' } } })
    renderSignup()

    await fillForm('taken@acme.test')
    await userEvent.click(screen.getByRole('button', { name: 'Create a workspace' }))

    expect(await screen.findByText('An account with this email already exists')).toBeInTheDocument()
    expect(screen.getByLabelText('Work email')).toHaveAccessibleDescription('An account with this email already exists')
  })

  it('shows a rate limit as the server words it, and anything else as Settle being unreachable', async () => {
    let attempts = 0
    mockFetch({
      'POST /api/auth/signup': () => {
        attempts += 1
        return attempts === 1
          ? { status: 429, body: { status: 429, message: 'Too many sign-ups from this address. Try again later.' } }
          : { status: 500, body: { status: 500, message: 'Internal error' } }
      },
    })
    renderSignup()

    await fillForm()
    await userEvent.click(screen.getByRole('button', { name: 'Create a workspace' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many sign-ups from this address. Try again later.')

    await userEvent.click(screen.getByRole('button', { name: 'Create a workspace' }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Settle could not be reached. Try again in a moment.'))
  })

  it('sends someone already signed in to Home', async () => {
    writeToken('test-token')
    mockFetch({ 'GET /api/auth/me': { body: { user: created.user, org: created.org } } })
    const router = renderSignup()

    await waitFor(() => expect(router.state.location.pathname).toBe('/home'))
  })

  it("puts the server's field errors next to their fields", async () => {
    mockFetch({
      'POST /api/auth/signup': {
        status: 400,
        body: { status: 400, message: 'Validation failed', errors: { orgName: 'Org name is at most 100 characters' } },
      },
    })
    renderSignup()

    await fillForm()
    await userEvent.click(screen.getByRole('button', { name: 'Create a workspace' }))

    expect(await screen.findByText('Org name is at most 100 characters')).toBeInTheDocument()
    expect(screen.getByLabelText('Organisation')).toHaveAccessibleDescription('Org name is at most 100 characters')
  })

  it('shows a message under each empty field and sends nothing', async () => {
    const fetchMock = mockFetch({})
    renderSignup()

    await userEvent.click(await screen.findByRole('button', { name: 'Create a workspace' }))

    expect(await screen.findByText('Write your work email, like name@company.com.')).toBeInTheDocument()
    expect(screen.getByText('Use 8 or more characters.')).toBeInTheDocument()
    expect(screen.getByText('Write your name as your team knows it.')).toBeInTheDocument()
    expect(screen.getByText('Write your organisation’s name.')).toBeInTheDocument()
    expect(signupCalls(fetchMock)).toHaveLength(0)
  })

  it('links back to sign-in', async () => {
    const router = renderSignup()

    await userEvent.click(await screen.findByRole('link', { name: 'Sign in' }))

    expect(router.state.location.pathname).toBe('/login')
  })

  it('sends one sign-up however often the form is submitted while it waits', async () => {
    const fetchMock = mockFetch({ 'POST /api/auth/signup': () => new Promise(() => {}) })
    renderSignup()

    await fillForm()
    const button = screen.getByRole('button', { name: 'Create a workspace' })
    await userEvent.click(button)
    fireEvent.submit(button.closest('form')!)
    await waitFor(() => expect(signupCalls(fetchMock)).toHaveLength(1))
  })
})
