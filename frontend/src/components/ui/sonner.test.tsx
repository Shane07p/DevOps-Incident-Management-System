import { act, render, screen } from '@testing-library/react'
import { toast } from 'sonner'
import { afterEach, describe, expect, it } from 'vitest'
import { ThemeProvider } from '@/components/theme/ThemeProvider'
import { Toaster } from './sonner'

afterEach(() => {
  act(() => toast.dismiss())
  localStorage.clear()
})

describe('Toaster', () => {
  it('shows a toast in the theme the person picked', async () => {
    localStorage.setItem('settle-theme', 'dark')
    render(
      <ThemeProvider>
        <Toaster />
      </ThemeProvider>,
    )

    act(() => {
      toast.success('Incident INC-7 acknowledged.')
    })

    const message = await screen.findByText('Incident INC-7 acknowledged.')
    expect(message.closest('[data-sonner-toaster]')).toHaveAttribute('data-sonner-theme', 'dark')
  })
})
