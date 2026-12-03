import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockFetch } from '@/test/fetchMock'
import { ToolsPage } from './ToolsPage'

const TOKEN = 'tt_3f9a0c7d2b1e4f6a8c5d9e0b1a2c3d4e5f60718293a4b5c6d7e8f9012345678'
const grafana = { id: 1, name: 'Grafana', createdAt: '2026-10-20T04:30:00Z', revokedAt: null }
const oldPrometheus = { id: 2, name: 'Old Prometheus', createdAt: '2026-10-18T04:30:00Z', revokedAt: '2026-10-19T04:30:00Z' }

function renderTools() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <ToolsPage />
    </QueryClientProvider>,
  )
}

const callsWith = (fetchMock: ReturnType<typeof mockFetch>, method: string) =>
  fetchMock.mock.calls.filter(([, init]) => init?.method === method)

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('ToolsPage', () => {
  it('lists tools, with Revoke only for tokens that still work', async () => {
    mockFetch({ 'GET /api/tools': { body: [grafana, oldPrometheus] } })
    renderTools()

    expect(await screen.findByText('Grafana')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Revoke Grafana' })).toBeInTheDocument()
    expect(screen.getByText(/^Revoked/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Revoke Old Prometheus' })).not.toBeInTheDocument()
  })

  it('shows how to connect a tool even before any is registered', async () => {
    mockFetch({ 'GET /api/tools': { body: [] } })
    renderTools()

    expect(await screen.findByText(/No tools yet/)).toBeInTheDocument()
    const connect = screen.getByRole('region', { name: 'Connect a tool' })
    expect(connect).toHaveTextContent('POST /webhooks/alerts')
    expect(connect).toHaveTextContent('Authorization: Bearer <tool token>')
  })

  it('lets keyboard users focus the labelled webhook payload example', async () => {
    const user = userEvent.setup()
    mockFetch({ 'GET /api/tools': { body: [] } })
    renderTools()

    const example = await screen.findByRole('region', { name: 'Webhook payload example' })
    expect(example).toHaveAttribute('tabindex', '0')
    await user.tab()
    expect(screen.getByRole('button', { name: 'Register tool' })).toHaveFocus()
    await user.tab()
    expect(example).toHaveFocus()
  })

  // TC-US-02a: the token is shown once, and closing the dialog drops it for good.
  it('shows the new token once, and drops it when the dialog closes', async () => {
    const user = userEvent.setup()
    mockFetch({
      'GET /api/tools': { body: [] },
      'POST /api/tools': { status: 201, body: { id: 3, name: 'Grafana', token: TOKEN, createdAt: '2026-10-29T04:30:00Z' } },
    })
    renderTools()

    await user.click(await screen.findByRole('button', { name: 'Register tool' }))
    const form = await screen.findByRole('dialog', { name: 'Register a tool' })
    await user.type(within(form).getByLabelText('Name'), 'Grafana')
    await user.click(within(form).getByRole('button', { name: 'Register tool' }))

    const tokenDialog = await screen.findByRole('dialog', { name: 'Copy the token for Grafana' })
    expect(within(tokenDialog).getByLabelText('Token')).toHaveValue(TOKEN)
    expect(within(tokenDialog).getByRole('alert')).toHaveTextContent("it can't be shown again")
    await user.click(within(tokenDialog).getByRole('button', { name: 'Copy' }))
    expect(await navigator.clipboard.readText()).toBe(TOKEN)
    expect(within(tokenDialog).getByRole('button', { name: 'Copied' })).toBeInTheDocument()

    await user.click(within(tokenDialog).getByRole('button', { name: 'Done' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.queryByDisplayValue(TOKEN)).not.toBeInTheDocument()

    // Opening the dialog again starts a new registration; the old token is not there.
    await user.click(screen.getByRole('button', { name: 'Register tool' }))
    const again = await screen.findByRole('dialog', { name: 'Register a tool' })
    expect(within(again).getByLabelText('Name')).toHaveValue('')
    expect(screen.queryByDisplayValue(TOKEN)).not.toBeInTheDocument()
  })

  it('shows a duplicate name on the field', async () => {
    const user = userEvent.setup()
    mockFetch({
      'GET /api/tools': { body: [grafana] },
      'POST /api/tools': { status: 409, body: { status: 409, message: "Tool with name 'grafana' already exists", errors: {} } },
    })
    renderTools()

    await user.click(await screen.findByRole('button', { name: 'Register tool' }))
    const form = await screen.findByRole('dialog', { name: 'Register a tool' })
    await user.type(within(form).getByLabelText('Name'), 'grafana')
    await user.click(within(form).getByRole('button', { name: 'Register tool' }))

    expect(await within(form).findByText("Tool with name 'grafana' already exists")).toBeInTheDocument()
  })

  // TC-US-02b: revoking needs a confirmation; cancelling sends nothing.
  it("puts the server's reason on the name field, and a failed request above the buttons", async () => {
    const user = userEvent.setup()
    let attempts = 0
    mockFetch({
      'GET /api/tools': { body: [] },
      'POST /api/tools': () => {
        attempts += 1
        if (attempts === 1) return { status: 400, body: { status: 400, message: 'Validation failed', errors: { name: 'Use at most 100 characters' } } }
        throw new TypeError('Failed to fetch')
      },
    })
    renderTools()

    await user.click(await screen.findByRole('button', { name: 'Register tool' }))
    const form = await screen.findByRole('dialog', { name: 'Register a tool' })
    await user.type(within(form).getByLabelText('Name'), 'Grafana')
    await user.click(within(form).getByRole('button', { name: 'Register tool' }))
    expect(await within(form).findByText('Use at most 100 characters')).toBeInTheDocument()

    await user.click(within(form).getByRole('button', { name: 'Register tool' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('Failed to fetch')
  })

  it('says so when the browser blocks the clipboard, and Escape drops the token', async () => {
    const user = userEvent.setup()
    const blocked = vi.spyOn(toast, 'error')
    mockFetch({
      'GET /api/tools': { body: [] },
      'POST /api/tools': { status: 201, body: { id: 3, name: 'Grafana', token: TOKEN, createdAt: '2026-10-29T04:30:00Z' } },
    })
    renderTools()

    await user.click(await screen.findByRole('button', { name: 'Register tool' }))
    const form = await screen.findByRole('dialog', { name: 'Register a tool' })
    await user.type(within(form).getByLabelText('Name'), 'Grafana')
    await user.click(within(form).getByRole('button', { name: 'Register tool' }))
    const tokenDialog = await screen.findByRole('dialog', { name: 'Copy the token for Grafana' })
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValueOnce(new Error('denied'))

    await user.click(within(tokenDialog).getByLabelText('Token'))
    await user.click(within(tokenDialog).getByRole('button', { name: 'Copy' }))
    await waitFor(() => expect(blocked).toHaveBeenCalledWith(expect.stringContaining('blocked the clipboard')))

    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.queryByDisplayValue(TOKEN)).not.toBeInTheDocument()
  })

  it('revokes a token only after confirmation', async () => {
    const user = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/tools': { body: [grafana] },
      'DELETE /api/tools/1': { status: 204, body: null },
    })
    renderTools()

    await user.click(await screen.findByRole('button', { name: 'Revoke Grafana' }))
    const confirm = await screen.findByRole('dialog', { name: "Revoke Grafana's token?" })
    await user.click(within(confirm).getByRole('button', { name: 'Cancel' }))
    expect(callsWith(fetchMock, 'DELETE')).toHaveLength(0)

    await user.click(screen.getByRole('button', { name: 'Revoke Grafana' }))
    const again = await screen.findByRole('dialog', { name: "Revoke Grafana's token?" })
    await user.click(within(again).getByRole('button', { name: 'Revoke token' }))
    await waitFor(() => expect(callsWith(fetchMock, 'DELETE')).toHaveLength(1))
  })

  it("shows the server's reason when a revoke fails", async () => {
    const failed = vi.spyOn(toast, 'error')
    mockFetch({
      'GET /api/tools': { body: [grafana] },
      'DELETE /api/tools/1': { status: 409, body: { status: 409, message: 'Grafana was already revoked' } },
    })
    renderTools()

    await userEvent.click(await screen.findByRole('button', { name: 'Revoke Grafana' }))
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Revoke token' }))
    await waitFor(() => expect(failed).toHaveBeenCalledWith('Grafana was already revoked'))
  })

  it('shows a failed load, and Try again loads the tools', async () => {
    let calls = 0
    mockFetch({
      'GET /api/tools': () => (++calls === 1 ? { status: 500, body: { status: 500, message: 'Tools are unavailable' } } : { body: [grafana] }),
    })
    renderTools()

    expect(await screen.findByText('Tools are unavailable')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('button', { name: 'Revoke Grafana' })).toBeInTheDocument()
  })
})
