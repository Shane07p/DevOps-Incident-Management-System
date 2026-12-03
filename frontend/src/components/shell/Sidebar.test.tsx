import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '@/auth/AuthProvider'
import { SidebarContent } from './Sidebar'

describe('SidebarContent', () => {
  it('shows the pages but no account menu when nobody is signed in', () => {
    render(
      <MemoryRouter>
        <QueryClientProvider client={new QueryClient()}>
          <AuthProvider>
            <SidebarContent onSearch={vi.fn()} />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    )

    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Account' })).not.toBeInTheDocument()
  })
})
