import { afterEach, describe, expect, it, vi } from 'vitest'
import { clearToken, readToken, writeToken } from './token'

afterEach(() => {
  vi.restoreAllMocks()
  clearToken()
})

describe('session token storage', () => {
  it('keeps the token for this tab', () => {
    writeToken('abc')
    expect(readToken()).toBe('abc')
    clearToken()
    expect(readToken()).toBeNull()
  })

  it('treats blocked storage as signed out instead of crashing', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError')
    })
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError')
    })

    expect(() => writeToken('abc')).not.toThrow()
    expect(readToken()).toBeNull()
    expect(() => clearToken()).not.toThrow()
  })
})
