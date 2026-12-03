import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ThemeProvider, useTheme } from './ThemeProvider'

function ThemeReadout() {
  const { theme, resolvedTheme, setTheme } = useTheme()
  return (
    <>
      <p>
        Theme {theme}, showing {resolvedTheme}
      </p>
      <button onClick={() => setTheme('dark')}>Dark</button>
    </>
  )
}

/** A stand-in for the system's colour scheme that can change while the app is open. */
function systemScheme(dark: boolean) {
  const listeners = new Set<() => void>()
  const query = {
    matches: dark,
    addEventListener: (_: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => listeners.delete(listener),
  }
  vi.spyOn(window, 'matchMedia').mockReturnValue(query as unknown as MediaQueryList)
  return {
    change(next: boolean) {
      query.matches = next
      listeners.forEach((listener) => listener())
    },
  }
}

afterEach(() => {
  vi.restoreAllMocks()
  localStorage.clear()
  document.documentElement.classList.remove('dark')
})

describe('ThemeProvider', () => {
  it('follows the system when it switches between light and dark', () => {
    const system = systemScheme(false)
    render(
      <ThemeProvider>
        <ThemeReadout />
      </ThemeProvider>,
    )
    expect(screen.getByText('Theme system, showing light')).toBeInTheDocument()

    act(() => system.change(true))
    expect(screen.getByText('Theme system, showing dark')).toBeInTheDocument()
    expect(document.documentElement).toHaveClass('dark')

    act(() => system.change(false))
    expect(document.documentElement).not.toHaveClass('dark')
  })

  it('falls back to the default theme, and still switches, when storage is blocked', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError')
    })
    render(
      <ThemeProvider defaultTheme="light">
        <ThemeReadout />
      </ThemeProvider>,
    )
    expect(screen.getByText('Theme light, showing light')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Dark' }))
    expect(screen.getByText('Theme dark, showing dark')).toBeInTheDocument()
  })

  it('refuses to be used outside the provider', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<ThemeReadout />)).toThrow('useTheme must be used inside ThemeProvider')
  })
})
