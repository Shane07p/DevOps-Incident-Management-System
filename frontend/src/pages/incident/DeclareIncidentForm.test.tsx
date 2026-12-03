import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { createMemoryRouter, RouterProvider, useParams } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockFetch, payments, users } from '@/test/fetchMock'
import { DeclareIncidentDialog } from './DeclareIncidentDialog'

type Routes = Parameters<typeof mockFetch>[0]

const declared = {
  id: 99,
  reference: 'INC-99',
  title: 'Checkout failing',
  description: 'Card payments time out.',
  service: { id: 1, name: 'Payments' },
  severity: 'SEV2',
  status: 'OPEN',
  version: 0,
  reporter: { id: 2, displayName: users[1].displayName },
  assignee: null,
  createdAt: '2026-11-20T08:30:00Z',
  responseTargetMinutes: 60,
  resolutionTargetMinutes: 480,
  responseDueAt: '2026-11-20T09:30:00Z',
  resolutionDueAt: '2026-11-20T16:30:00Z',
  timeline: [],
}

function DialogFromButton() {
  const [open, setOpen] = useState(true)
  return (
    <>
      <p>Dialog {open ? 'open' : 'closed'}</p>
      <DeclareIncidentDialog open={open} onOpenChange={setOpen} />
    </>
  )
}

function IncidentStub() {
  return <p>Incident {useParams().id}</p>
}

function renderDialog(routes: Routes) {
  const fetchMock = mockFetch({
    // The AI helpers answer nothing here; the form must work without them.
    'GET /api/incidents/duplicate-check': { body: { duplicate: false, incident: null } },
    'POST /api/incidents/triage-hint': { status: 503, body: { message: 'AI service unavailable' } },
    ...routes,
  })
  const router = createMemoryRouter(
    [
      { path: '/', element: <DialogFromButton /> },
      { path: '/incidents/:id', element: <IncidentStub /> },
    ],
    { initialEntries: ['/'] },
  )
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { fetchMock, router }
}

async function choose(field: string, option: RegExp | string) {
  const picker = screen.getByRole('combobox', { name: field })
  // The service picker waits for the services to load.
  await waitFor(() => expect(picker).toBeEnabled())
  await userEvent.click(picker)
  await userEvent.click(await screen.findByRole('option', { name: option }))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Declare incident dialog', () => {
  it('closes on Cancel without declaring anything', async () => {
    const { fetchMock } = renderDialog({ 'GET /api/services': { body: [payments] } })

    const dialog = await screen.findByRole('dialog', { name: 'Declare an incident' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByText('Dialog closed')).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(0)
  })

  it('closes once the incident is declared and opens it', async () => {
    const { fetchMock, router } = renderDialog({
      'GET /api/services': { body: [payments] },
      'POST /api/incidents': { status: 201, body: declared },
    })

    await screen.findByRole('dialog', { name: 'Declare an incident' })
    await userEvent.type(screen.getByLabelText('Title'), 'Checkout failing')
    await userEvent.type(screen.getByLabelText('Description'), 'Card payments time out.')
    await choose('Service', 'Payments')
    await choose('Severity', /SEV2/)
    await userEvent.click(screen.getByRole('button', { name: 'Declare incident' }))

    expect(await screen.findByText('Incident 99')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/incidents/99')
    const post = fetchMock.mock.calls.find(([url, init]) => url === '/api/incidents' && init?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      title: 'Checkout failing',
      description: 'Card payments time out.',
      serviceId: 1,
      severity: 'SEV2',
    })
  })
})

describe('Declare incident form', () => {
  it("shows the chosen service's targets for the chosen severity", async () => {
    renderDialog({ 'GET /api/services': { body: [payments] } })

    await screen.findByRole('dialog', { name: 'Declare an incident' })
    await choose('Service', 'Payments')
    await choose('Severity', /SEV3/)

    const next = screen.getByRole('region', { name: 'What happens next' })
    expect(within(next).getByText('Response target').nextElementSibling).toHaveTextContent('4 h')
    expect(within(next).getByText('Resolution target').nextElementSibling).toHaveTextContent('2 d')
  })

  it('points to the Services page when there are no services yet', async () => {
    renderDialog({ 'GET /api/services': { body: [] } })

    const dialog = await screen.findByRole('dialog', { name: 'Declare an incident' })
    expect(await within(dialog).findByText(/There are no services yet/)).toBeInTheDocument()
    expect(within(dialog).getByRole('link', { name: 'Services' })).toHaveAttribute('href', '/services')
  })
})
