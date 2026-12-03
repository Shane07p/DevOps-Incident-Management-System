import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockFetch } from '@/test/fetchMock'
import { IntegrationsPage } from './IntegrationsPage'

const notConnected = {
  connected: false, prometheusUrl: null, prometheusUser: null, lokiUrl: null, lokiUser: null, tokenSaved: false,
  serviceLabel: 'service', requestsMetric: 'http_requests_total', statusLabel: 'status',
  durationMetric: 'http_request_duration_seconds', logServiceLabel: null, updatedAt: null, updatedBy: null,
}

const connected = {
  ...notConnected, connected: true, tokenSaved: true,
  prometheusUrl: 'https://prometheus.example.net/api/prom', prometheusUser: '123456',
  lokiUrl: 'https://logs.example.net', lokiUser: '654321',
  updatedAt: '2026-11-13T04:30:00Z', updatedBy: 'Dev Admin', version: 0,
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <IntegrationsPage />
    </QueryClientProvider>,
  )
}

const bodyOf = (fetchMock: ReturnType<typeof mockFetch>, method: string) =>
  JSON.parse(String(fetchMock.mock.calls.find(([, init]) => init?.method === method)?.[1]?.body))

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('IntegrationsPage', () => {
  // Vercel can serve this frontend before Render serves the backend that added the log label.
  it('still opens against a backend that sends no log service label', async () => {
    const { logServiceLabel: _dropped, ...fromOlderBackend } = connected
    mockFetch({ 'GET /api/settings/telemetry': { body: fromOlderBackend } })
    renderPage()

    expect(await screen.findByText(/Connected by Dev Admin/)).toBeInTheDocument()
    expect(screen.getByLabelText('Log service label')).toHaveValue('')
  })

  // Grafana Cloud labels OTLP logs service_name while the metrics keep their own label (D49).
  it('sends a separate label for log lines, and leaves it empty to use the service label', async () => {
    const user = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/settings/telemetry': { body: connected },
      'PUT /api/settings/telemetry': { body: { ...connected, logServiceLabel: 'service_name' } },
    })
    renderPage()

    const logLabel = await screen.findByLabelText('Log service label')
    expect(logLabel).toHaveValue('')
    await user.type(logLabel, 'service_name')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(bodyOf(fetchMock, 'PUT')).toMatchObject({ serviceLabel: 'service', logServiceLabel: 'service_name' }))
    expect(await screen.findByLabelText('Log service label')).toHaveValue('service_name')
  })

  it('connects Grafana: the first save needs a token, and the naming starts at the defaults', async () => {
    const user = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/settings/telemetry': { body: notConnected },
      'PUT /api/settings/telemetry': { body: connected },
    })
    renderPage()

    expect(await screen.findByText(/Not connected/)).toBeInTheDocument()
    expect(screen.getByLabelText('Service label')).toHaveValue('service')
    await user.type(screen.getByLabelText('Loki URL'), 'https://logs.example.net')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText('Enter the read-only token')).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false)

    await user.type(screen.getByLabelText('Read-only token'), 'glc_secret')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText(/Connected by Dev Admin/)).toBeInTheDocument()
    expect(bodyOf(fetchMock, 'PUT')).toMatchObject({ lokiUrl: 'https://logs.example.net', token: 'glc_secret', serviceLabel: 'service' })
    expect(bodyOf(fetchMock, 'PUT')).not.toHaveProperty('expectedVersion')
    // The token is gone from the page once saved.
    expect(screen.getByLabelText('Read-only token')).toHaveValue('')
  })

  // The browser must not take the Grafana fields for the Settle sign-in and fill in its email and password.
  it('keeps the browser from filling in a saved sign-in', async () => {
    mockFetch({ 'GET /api/settings/telemetry': { body: notConnected } })
    renderPage()

    expect(await screen.findByLabelText('Read-only token')).toHaveAttribute('autocomplete', 'new-password')
    expect(screen.getByLabelText('Prometheus user')).toHaveAttribute('autocomplete', 'off')
    expect(screen.getByLabelText('Loki user')).toHaveAttribute('autocomplete', 'off')
  })

  it('never shows the saved token, and an empty token field keeps it', async () => {
    const user = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/settings/telemetry': { body: connected },
      'PUT /api/settings/telemetry': { body: connected },
    })
    renderPage()

    const token = await screen.findByLabelText('Read-only token')
    expect(token).toHaveValue('')
    expect(token).toHaveAttribute('placeholder', 'Saved. Leave empty to keep it.')
    expect(token).toHaveAttribute('type', 'password')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(true))
    expect(bodyOf(fetchMock, 'PUT')).toMatchObject({ token: '', prometheusUser: '123456', expectedVersion: 0 })
  })

  it('reloads Grafana settings and shows the message after a stale save', async () => {
    const user = userEvent.setup()
    const message = 'Someone else changed these settings; reload to see their changes'
    let stale = false
    const fetchMock = mockFetch({
      'GET /api/settings/telemetry': () => ({
        body: stale ? { ...connected, version: 1, lokiUser: '987654' } : connected,
      }),
      'PUT /api/settings/telemetry': () => {
        stale = true
        return { status: 409, body: { status: 409, message, errors: {} } }
      },
    })
    renderPage()

    const lokiUser = await screen.findByLabelText('Loki user')
    await user.clear(lokiUser)
    await user.type(lokiUser, 'old-edit')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText(message)).toHaveAttribute('role', 'alert')
    await waitFor(() => expect(lokiUser).toHaveValue('987654'))
    expect(bodyOf(fetchMock, 'PUT')).toMatchObject({ expectedVersion: 0, lokiUser: 'old-edit' })
  })

  it('refuses names that are not Prometheus names, and a URL that is not one, before asking the server', async () => {
    const user = userEvent.setup()
    const fetchMock = mockFetch({ 'GET /api/settings/telemetry': { body: connected } })
    renderPage()

    const label = await screen.findByLabelText('Service label')
    await user.clear(label)
    await user.type(label, 'service"} or {{x="1')
    await user.clear(screen.getByLabelText('Loki URL'))
    await user.type(screen.getByLabelText('Loki URL'), 'logs.example.net')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('Letters, digits, and _ only, not starting with a digit')).toBeInTheDocument()
    expect(screen.getByText('Enter a URL that starts with https://')).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false)
  })

  it("shows the server's reason on the field it names", async () => {
    const user = userEvent.setup()
    mockFetch({
      'GET /api/settings/telemetry': { body: connected },
      'PUT /api/settings/telemetry': {
        status: 400,
        body: { status: 400, message: 'Validation failed', errors: { lokiUrl: 'The URL must not point to a private or local network address' } },
      },
    })
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Save' }))

    expect(await screen.findByText('The URL must not point to a private or local network address')).toBeInTheDocument()
  })

  it('tests each store and says which one failed', async () => {
    const user = userEvent.setup()
    mockFetch({
      'GET /api/settings/telemetry': { body: connected },
      'POST /api/settings/telemetry/test': { body: { prometheus: 'ok', loki: 'Logs are unavailable right now' } },
    })
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Test connection' }))

    const results = await screen.findByRole('list', { name: 'Connection test' })
    expect(within(results).getByText('works')).toBeInTheDocument()
    expect(within(results).getByText('Logs are unavailable right now')).toBeInTheDocument()
  })

  it('disconnects only after a confirmation', async () => {
    const user = userEvent.setup()
    let deleted = false
    const fetchMock = mockFetch({
      'GET /api/settings/telemetry': () => ({ body: deleted ? notConnected : connected }),
      'DELETE /api/settings/telemetry': () => {
        deleted = true
        return { status: 204, body: null }
      },
    })
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Disconnect' }))
    const dialog = await screen.findByRole('dialog', { name: 'Disconnect Grafana?' })
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(false)
    await user.click(within(dialog).getByRole('button', { name: 'Disconnect' }))

    expect(await screen.findByText(/Not connected/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Test connection' })).not.toBeInTheDocument()
  })

  it('puts a reason for an unknown field, or a failure without fields, above the buttons', async () => {
    const user = userEvent.setup()
    let calls = 0
    mockFetch({
      'GET /api/settings/telemetry': { body: connected },
      'PUT /api/settings/telemetry': () =>
        ++calls === 1
          ? { status: 400, body: { status: 400, message: 'Validation failed', errors: { orgId: 'One connection per org' } } }
          : { status: 503, body: { status: 503, message: 'Settle is restarting' } },
    })
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Save' }))
    expect(await screen.findByText('One connection per org')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText('Settle is restarting')).toBeInTheDocument()
  })

  it("shows why a test or a disconnect failed, and Keep it closes the dialog", async () => {
    const user = userEvent.setup()
    const failed = vi.spyOn(toast, 'error')
    mockFetch({
      'GET /api/settings/telemetry': { body: { ...connected, updatedBy: null, updatedAt: null } },
      'POST /api/settings/telemetry/test': { status: 503, body: { status: 503, message: 'Grafana did not answer' } },
      'DELETE /api/settings/telemetry': { status: 500, body: { status: 500, message: 'The token could not be deleted' } },
    })
    renderPage()

    expect(await screen.findByText(/^Connected\. Logs, metrics/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Test connection' }))
    await waitFor(() => expect(failed).toHaveBeenCalledWith('Grafana did not answer'))

    await user.click(screen.getByRole('button', { name: 'Disconnect' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Keep it' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())

    await user.click(screen.getByRole('button', { name: 'Disconnect' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Disconnect' }))
    await waitFor(() => expect(failed).toHaveBeenCalledWith('The token could not be deleted'))
  })

  it('shows a failed load, and Try again loads the connection', async () => {
    const user = userEvent.setup()
    let calls = 0
    mockFetch({
      'GET /api/settings/telemetry': () =>
        ++calls === 1 ? { status: 500, body: { status: 500, message: 'Settings are unavailable' } } : { body: connected },
    })
    renderPage()

    expect(await screen.findByText('Settings are unavailable')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('button', { name: 'Test connection' })).toBeInTheDocument()
  })
})
