import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Role } from '@/api/schemas'
import { clearToken, writeToken } from '@/api/token'
import { AuthProvider } from '@/auth/AuthProvider'
import { ThemeProvider } from '@/components/theme/ThemeProvider'
import { TooltipProvider } from '@/components/ui/tooltip'
import { routes } from '@/router'
import { devOrg, mockFetch, payments, users } from '@/test/fetchMock'

const signedIn: Record<Role, unknown> = {
  ADMIN: users[0],
  ENGINEER: users[1],
  VIEWER: { id: 3, email: 'viewer@settle.local', displayName: 'Dev Viewer', role: 'VIEWER' },
}

// The clock is 11:30 IST on Wed 28 Oct: engineer is on until 17:00 IST, then admin until 21:00 IST.
const NOW = '2026-10-28T06:00:00Z'
const engineerShift = { id: 11, responderId: 2, responderName: 'engineer', startTime: '2026-10-28T03:30:00Z', endTime: '2026-10-28T11:30:00Z' }
const adminShift = { id: 12, responderId: 1, responderName: 'admin', startTime: '2026-10-28T11:30:00Z', endTime: '2026-10-28T15:30:00Z' }
const schedule = { serviceId: 1, fallbackContactId: 1, fallbackContactName: 'admin', version: 0, shifts: [engineerShift, adminShift] }

type Routes = Parameters<typeof mockFetch>[0]

function renderSchedules(role: Role, extraRoutes: Routes = {}) {
  writeToken('test-token')
  const fetchMock = mockFetch({
    'GET /api/auth/me': { body: { user: signedIn[role], org: devOrg } },
    'GET /api/services': { body: [payments] },
    'GET /api/services/1/on-call': { body: schedule },
    'GET /api/users': { body: users },
    ...extraRoutes,
  })
  const router = createMemoryRouter(routes, { initialEntries: ['/schedules'] })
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
  return fetchMock
}

const puts = (fetchMock: ReturnType<typeof mockFetch>) => fetchMock.mock.calls.filter(([, init]) => init?.method === 'PUT')
const sentBody = (fetchMock: ReturnType<typeof mockFetch>) => JSON.parse(String(puts(fetchMock)[0][1]?.body))

// Fills the add-shift form; times are what an Admin types, in IST.
async function fillShift(responder: string, start: string, end: string) {
  const form = await screen.findByRole('form', { name: 'Add a shift' })
  await userEvent.click(within(form).getByLabelText('Responder'))
  await userEvent.click(await screen.findByRole('option', { name: responder }))
  fireEvent.change(within(form).getByLabelText('Starts (IST)'), { target: { value: start } })
  fireEvent.change(within(form).getByLabelText('Ends (IST)'), { target: { value: end } })
  await userEvent.click(within(form).getByRole('button', { name: 'Add shift' }))
  return form
}

beforeEach(() => {
  // Only Date is faked, so timers and user events run normally.
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(NOW))
})

afterEach(() => {
  vi.useRealTimers()
  clearToken()
  vi.unstubAllGlobals()
})

describe('SchedulesPage', () => {
  it('shows who is on call now, who is next, and the fallback contact, in IST', async () => {
    renderSchedules('VIEWER')

    const now = await screen.findByRole('region', { name: 'On call now' })
    expect(now).toHaveTextContent('engineer')
    expect(now).toHaveTextContent('Until 28 Oct, 17:00 IST')
    expect(screen.getByRole('region', { name: 'Next' })).toHaveTextContent('adminFrom 28 Oct, 17:00 IST')
    expect(screen.getByRole('region', { name: 'Today’s coverage' })).toHaveTextContent('Fallback contact: admin.')
  })

  // 11:30 IST on 28 Oct: engineer 09:00–17:00, admin 17:00–21:00, the fallback (admin) before and after.
  it("draws today's shifts and gaps, names the gaps, and marks the shift on now", async () => {
    renderSchedules('VIEWER')

    const day = await screen.findByRole('figure', { name: "Today's coverage, in IST" })
    expect(day).toHaveTextContent('engineer, 28 Oct, 09:00 IST to 28 Oct, 17:00 IST')
    expect(day).toHaveTextContent('21:00 to 24:00: admin, the fallback')
    expect(day).toHaveTextContent('Now 11:30')
    expect(screen.getByText('2 gaps today').parentElement).toHaveTextContent('00:00–09:00 and 21:00–24:00. admin, the fallback, gets new incidents then.')
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows.map((row) => row.lastElementChild?.textContent)).toEqual(['On call now', 'Upcoming'])
  })

  it('lets a Viewer read the schedule without changing it', async () => {
    renderSchedules('VIEWER')

    await screen.findByRole('region', { name: 'On call now' })
    expect(screen.getAllByRole('row')).toHaveLength(3)
    expect(screen.queryByRole('button', { name: /^Remove/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('form', { name: 'Add a shift' })).not.toBeInTheDocument()
  })

  // TC-FR-15.1b: an overlapping shift is refused on the form, and nothing is sent.
  it('shows an overlapping shift as an error on the form and sends nothing', async () => {
    const fetchMock = renderSchedules('ADMIN', { 'PUT /api/services/1/on-call': { body: schedule } })

    const form = await fillShift('Dev Engineer (engineer@settle.local)', '2026-10-28T10:00', '2026-10-28T12:00')

    expect(await within(form).findByRole('alert')).toHaveTextContent(
      "This overlaps engineer's shift, 28 Oct, 09:00 IST to 28 Oct, 17:00 IST.",
    )
    expect(puts(fetchMock)).toHaveLength(0)
  })

  it('refuses a shift that ends before it starts', async () => {
    const fetchMock = renderSchedules('ADMIN')

    const form = await fillShift('Dev Engineer (engineer@settle.local)', '2026-10-29T17:00', '2026-10-29T09:00')

    expect(await within(form).findByText('End the shift after it starts')).toBeInTheDocument()
    expect(puts(fetchMock)).toHaveLength(0)
  })

  it('adds a shift by sending the whole schedule with the new shift in UTC', async () => {
    const fetchMock = renderSchedules('ADMIN', { 'PUT /api/services/1/on-call': { body: schedule } })

    await fillShift('Dev Engineer (engineer@settle.local)', '2026-10-29T09:00', '2026-10-29T17:00')

    await waitFor(() => expect(puts(fetchMock)).toHaveLength(1))
    expect(puts(fetchMock)[0][0]).toBe('/api/services/1/on-call')
    expect(sentBody(fetchMock)).toEqual({
      fallbackContactId: 1,
      shifts: [
        { responderId: 2, startTime: engineerShift.startTime, endTime: engineerShift.endTime },
        { responderId: 1, startTime: adminShift.startTime, endTime: adminShift.endTime },
        { responderId: 2, startTime: '2026-10-29T03:30:00.000Z', endTime: '2026-10-29T11:30:00.000Z' },
      ],
      expectedVersion: 0,
    })
  })

  it("shows the server's overlap error on the form", async () => {
    renderSchedules('ADMIN', {
      'PUT /api/services/1/on-call': {
        status: 400,
        body: { status: 400, message: 'Validation failed', errors: { shifts: 'Shifts cannot overlap for the same service' } },
      },
    })

    const form = await fillShift('Dev Admin (admin@settle.local)', '2026-10-29T09:00', '2026-10-29T17:00')

    expect(await within(form).findByRole('alert')).toHaveTextContent('Shifts cannot overlap for the same service')
  })

  it('removes a shift only after confirmation', async () => {
    const fetchMock = renderSchedules('ADMIN', { 'PUT /api/services/1/on-call': { body: { ...schedule, shifts: [adminShift] } } })

    await userEvent.click(await screen.findByRole('button', { name: "Remove engineer's shift from 28 Oct, 09:00 IST" }))
    const confirm = await screen.findByRole('dialog', { name: 'Remove this shift?' })
    expect(puts(fetchMock)).toHaveLength(0)
    await userEvent.click(within(confirm).getByRole('button', { name: 'Remove shift' }))

    await waitFor(() => expect(puts(fetchMock)).toHaveLength(1))
    expect(sentBody(fetchMock)).toEqual({
      fallbackContactId: 1,
      shifts: [{ responderId: 1, startTime: adminShift.startTime, endTime: adminShift.endTime }],
      expectedVersion: 0,
    })
  })

  it('asks for a fallback contact before the first shift, then saves it', async () => {
    const empty = { serviceId: 1, fallbackContactId: null, fallbackContactName: null, version: 0, shifts: [] }
    const fetchMock = renderSchedules('ADMIN', {
      'GET /api/services/1/on-call': { body: empty },
      'PUT /api/services/1/on-call': { body: { ...empty, fallbackContactId: 2, fallbackContactName: 'engineer' } },
    })

    expect(await screen.findByText(/Set a fallback contact first/)).toBeInTheDocument()
    expect(screen.queryByRole('form', { name: 'Add a shift' })).not.toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('Contact')).toBeEnabled())
    await userEvent.click(screen.getByLabelText('Contact'))
    await userEvent.click(await screen.findByRole('option', { name: 'Dev Engineer (engineer@settle.local)' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save fallback' }))

    await waitFor(() => expect(puts(fetchMock)).toHaveLength(1))
    expect(sentBody(fetchMock)).toEqual({ fallbackContactId: 2, shifts: [], expectedVersion: 0 })
    expect(await screen.findByRole('form', { name: 'Add a shift' })).toBeInTheDocument()
  })

  it('switches to the service chosen in the picker', async () => {
    const checkout = { ...payments, id: 2, name: 'Checkout' }
    const fetchMock = renderSchedules('ADMIN', {
      'GET /api/services': { body: [payments, checkout] },
      'GET /api/services/2/escalation-policy': { status: 404, body: { status: 404, message: 'No policy' } },
      'GET /api/services/2/on-call': { body: { fallbackContactId: null, fallbackContactName: null, version: 0, shifts: [] } },
    })
    await userEvent.click(await screen.findByRole('combobox', { name: 'Service' }))
    await userEvent.click(await screen.findByRole('option', { name: 'Checkout' }))
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/services/2/'))).toBe(true))
  })

  it('says there are no services yet', async () => {
    renderSchedules('ADMIN', { 'GET /api/services': { body: [] } })
    expect(await screen.findByText('No services yet. On-call schedules belong to a service, so an Admin adds services first.')).toBeInTheDocument()
  })

  it('shows a failed load, and Try again loads the services', async () => {
    let calls = 0
    renderSchedules('VIEWER', {
      'GET /api/services': () => (++calls === 1 ? { status: 500, body: { status: 500, message: 'Services are unavailable' } } : { body: [] }),
    })
    expect(await screen.findByText('Services are unavailable')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('No services yet. On-call schedules belong to a service, so an Admin adds services first.')).toBeInTheDocument()
  })

  it('marks ended shifts and names the next of several later shifts', async () => {
    const ended = { id: 10, responderId: 2, responderName: 'engineer', startTime: '2026-10-28T01:00:00Z', endTime: '2026-10-28T03:00:00Z' }
    const late = { id: 13, responderId: 2, responderName: 'engineer', startTime: '2026-10-28T16:00:00Z', endTime: '2026-10-28T18:00:00Z' }
    renderSchedules('VIEWER', { 'GET /api/services/1/on-call': { body: { ...schedule, shifts: [late, ended, engineerShift, adminShift] } } })

    expect(await screen.findByText('Ended')).toBeInTheDocument()
    expect(screen.getAllByText('Upcoming')).toHaveLength(2)
  })

  it("shows why removing a shift failed, and Cancel or Escape keeps the shift", async () => {
    const failed = vi.spyOn(toast, 'error')
    const fetchMock = renderSchedules('ADMIN', {
      'PUT /api/services/1/on-call': { status: 409, body: { status: 409, message: 'Someone else changed this schedule' } },
    })
    const remove = await screen.findByRole('button', { name: "Remove engineer's shift from 28 Oct, 09:00 IST" })

    await userEvent.click(remove)
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await userEvent.click(remove)
    await screen.findByRole('dialog')
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(puts(fetchMock)).toHaveLength(0)

    await userEvent.click(remove)
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Remove shift' }))
    await waitFor(() => expect(failed).toHaveBeenCalledWith('Someone else changed this schedule'))
  })

  it("puts the server's reasons under the fallback contact", async () => {
    const empty = { serviceId: 1, fallbackContactId: null, fallbackContactName: null, version: 0, shifts: [] }
    let calls = 0
    renderSchedules('ADMIN', {
      'GET /api/services/1/on-call': { body: empty },
      'PUT /api/services/1/on-call': () =>
        ++calls === 1
          ? { status: 400, body: { status: 400, message: 'Validation failed', errors: { fallbackContactId: 'That person is disabled.' } } }
          : { status: 503, body: { status: 503, message: 'Settle is restarting' } },
    })

    await waitFor(() => expect(screen.getByLabelText('Contact')).toBeEnabled())
    await userEvent.click(screen.getByLabelText('Contact'))
    await userEvent.click(await screen.findByRole('option', { name: 'Dev Engineer (engineer@settle.local)' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save fallback' }))
    expect(await screen.findByText('That person is disabled.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Save fallback' }))
    expect(await screen.findByText('Settle is restarting')).toBeInTheDocument()
  })

  it('shows a failed schedule load, and Try again loads it', async () => {
    let calls = 0
    renderSchedules('VIEWER', {
      'GET /api/services/1/on-call': () =>
        ++calls === 1 ? { status: 500, body: { status: 500, message: 'The schedule is unavailable' } } : { body: schedule },
    })
    expect(await screen.findByText('The schedule is unavailable')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(screen.queryByText('The schedule is unavailable')).not.toBeInTheDocument())
  })
})
