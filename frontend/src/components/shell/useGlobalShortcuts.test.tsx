import { fireEvent, render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useGlobalShortcuts } from './useGlobalShortcuts'

function Shortcuts({ onShortcuts }: { onShortcuts: () => void }) {
  useGlobalShortcuts({ onToggleSearch: vi.fn(), onShortcuts })
  return null
}

afterEach(() => {
  // Drop the per-test platform so navigator.platform reads from jsdom again.
  delete (navigator as { platform?: string }).platform
})

describe('modKey', () => {
  it('names the modifier ⌘ on a Mac', async () => {
    vi.resetModules()
    Object.defineProperty(navigator, 'platform', { value: 'MacIntel', configurable: true })
    const { modKey } = await import('./useGlobalShortcuts')
    expect(modKey).toBe('⌘')
  })

  it('names the modifier Ctrl elsewhere', async () => {
    vi.resetModules()
    Object.defineProperty(navigator, 'platform', { value: 'Win32', configurable: true })
    const { modKey } = await import('./useGlobalShortcuts')
    expect(modKey).toBe('Ctrl')
  })
})

describe('useGlobalShortcuts', () => {
  it('answers a key that comes from the document itself, not from a field', () => {
    const onShortcuts = vi.fn()
    render(
      <MemoryRouter>
        <Shortcuts onShortcuts={onShortcuts} />
      </MemoryRouter>,
    )

    fireEvent.keyDown(document, { key: '?' })

    expect(onShortcuts).toHaveBeenCalledOnce()
  })
})
