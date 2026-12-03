import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LANDING_STYLES, useLandingKit } from './kit'

const sheets = () => [...document.head.querySelectorAll<HTMLLinkElement>('link[data-landing]')]
const scripts = () => [...document.body.querySelectorAll<HTMLScriptElement>('script[data-landing]')]

// Each tag loads when the test says so: a load or an error event, as a browser would fire.
async function finish(tag: HTMLLinkElement | HTMLScriptElement, event: 'load' | 'error') {
  await act(async () => {
    tag.dispatchEvent(new Event(event))
  })
}

afterEach(() => {
  delete window.__settleLandingKit
  vi.useRealTimers()
})

describe('useLandingKit', () => {
  it('waits for every stylesheet, even one that fails, then starts the scripts in order and cleans up', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const { result, unmount } = renderHook(() => useLandingKit())
    const root = document.documentElement

    expect(root.getAttribute('data-type')).toBe('software')
    expect(sheets()).toHaveLength(LANDING_STYLES.length)
    expect(result.current).toBe(false)

    const [first, ...rest] = sheets()
    await finish(first, 'error')
    for (const sheet of rest) await finish(sheet, 'load')
    expect(result.current).toBe(true)
    expect(window.__settleLandingKit).toBe(true)

    // The background script first, then each module once the one before it has loaded or failed.
    expect(scripts().map((script) => script.getAttribute('src'))).toEqual(['/landing/assets/backgrounds/backgrounds.js'])
    await finish(scripts()[0], 'load')
    expect(scripts()[1].type).toBe('module')
    await finish(scripts()[1], 'error')
    for (let i = 2; i < 5; i++) await finish(scripts()[i], 'load')
    expect(scripts()).toHaveLength(5)

    act(() => vi.advanceTimersByTime(2500))
    expect(root.classList.contains('m-enter-done')).toBe(true)
    expect(root.classList.contains('mo-safe')).toBe(true)

    unmount()
    expect(sheets()).toHaveLength(0)
    expect(scripts()).toHaveLength(0)
    expect(root.hasAttribute('data-type')).toBe(false)
    expect(root.classList.contains('mo-js')).toBe(false)
  })

  it('stops before the cleanup has run when the page goes away while the styles load', async () => {
    const { result, unmount } = renderHook(() => useLandingKit())
    const pending = sheets()
    unmount()
    for (const sheet of pending) await finish(sheet, 'load')
    expect(result.current).toBe(false)
    expect(window.__settleLandingKit).toBeUndefined()
  })

  it('reloads instead of starting the kit a second time in one page load', () => {
    window.__settleLandingKit = true
    const { result } = renderHook(() => useLandingKit())
    expect(sheets()).toHaveLength(0)
    expect(result.current).toBe(false)
  })
})
