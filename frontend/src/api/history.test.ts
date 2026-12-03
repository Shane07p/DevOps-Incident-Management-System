import { describe, expect, it } from 'vitest'
import { buildSearchQuery } from './history'

describe('buildSearchQuery', () => {
  it('sends no query string when nothing is searched or filtered', () => {
    expect(buildSearchQuery({})).toBe('')
    expect(buildSearchQuery({ q: '   ' })).toBe('')
  })

  it('trims the text and keeps a zero-based page', () => {
    expect(buildSearchQuery({ q: ' disk full ', severity: 'SEV1', page: 0 })).toBe('?q=disk+full&severity=SEV1&page=0')
  })
})
