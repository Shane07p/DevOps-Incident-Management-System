import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockFetch, payments } from '@/test/fetchMock'
import { NewIncidentPage } from './NewIncidentPage'

afterEach(() => vi.unstubAllGlobals())

describe('NewIncidentPage', () => {
  it('goes back to the incident list on Cancel', async () => {
    mockFetch({ 'GET /api/services': { body: [payments] } })
    const router = createMemoryRouter(
      [
        { path: '/incidents/new', element: <NewIncidentPage /> },
        { path: '/incidents', element: <p>All incidents</p> },
      ],
      { initialEntries: ['/incidents/new'] },
    )
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    )

    expect(screen.getByRole('heading', { name: 'Declare incident' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(await screen.findByText('All incidents')).toBeInTheDocument()
  })
})
