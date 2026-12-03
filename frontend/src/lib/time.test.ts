import { describe, expect, it } from 'vitest'
import { formatIst, formatIstClock, formatMinutes, istDayStart, istInputToUtc } from './time'

describe('formatMinutes', () => {
  it.each([
    [15, '15 min'],
    [60, '1 h'],
    [90, '1 h 30 min'],
    [1440, '1 d'],
    [1505, '1 d 1 h 5 min'],
  ])('%i minutes read "%s"', (minutes, text) => {
    expect(formatMinutes(minutes)).toBe(text)
  })

  it('reads 0 min for a zero target rather than an empty string', () => {
    expect(formatMinutes(0)).toBe('0 min')
  })
})

describe('IST helpers', () => {
  it('shows a UTC time in IST', () => {
    expect(formatIst('2026-10-20T08:35:00Z')).toBe('20 Oct, 14:05 IST')
  })

  it('reads a time typed in IST as UTC', () => {
    expect(istInputToUtc('2026-10-28T09:00')).toBe('2026-10-28T03:30:00.000Z')
  })

  it('finds midnight IST and reads the end of the day as 24:00', () => {
    const dayStart = istDayStart(Date.parse('2026-10-28T20:00:00Z'))
    expect(new Date(dayStart).toISOString()).toBe('2026-10-28T18:30:00.000Z')
    expect(formatIstClock(dayStart)).toBe('00:00')
    expect(formatIstClock(dayStart + 86_400_000, dayStart + 86_400_000)).toBe('24:00')
  })
})
