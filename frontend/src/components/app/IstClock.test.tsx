import { act, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { IstClock } from './IstClock'

afterEach(() => vi.useRealTimers())

describe('IstClock', () => {
  it('shows the time in IST and keeps it current', () => {
    vi.useFakeTimers()
    // 09:59:30 UTC is 15:29:30 IST.
    vi.setSystemTime(new Date('2026-11-20T09:59:30Z'))
    const { container } = render(<IstClock />)
    expect(container).toHaveTextContent('15:29')
    expect(container).toHaveTextContent('IST')

    act(() => vi.advanceTimersByTime(30_000))
    expect(container).toHaveTextContent('15:30')
  })

  it('fills the ring through the hour', () => {
    vi.useFakeTimers()
    // 15:45:00 IST: three quarters of the way through the hour.
    vi.setSystemTime(new Date('2026-11-20T10:15:00Z'))
    const { container } = render(<IstClock />)
    const ring = container.querySelector('circle[stroke="var(--primary)"]')
    expect(ring).toHaveAttribute('stroke-dasharray', '546.6 728.8')
  })
})
