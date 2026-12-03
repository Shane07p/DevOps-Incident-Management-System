import { render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ProductWall } from './ProductWall'

let frames: FrameRequestCallback[] = []
const flushFrame = () => {
  const due = frames
  frames = []
  due.forEach((callback) => callback(0))
}
const move = (x: number, y: number) => window.dispatchEvent(new MouseEvent('pointermove', { clientX: x, clientY: y }) as PointerEvent)
const wallOf = (container: HTMLElement) => container.querySelector<HTMLElement>('[style], div')!

beforeEach(() => {
  frames = []
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => frames.push(callback))
  vi.stubGlobal('cancelAnimationFrame', () => {})
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({
    left: 0, top: 0, right: 100, bottom: 100, width: 100, height: 100, x: 0, y: 0, toJSON: () => ({}),
  } as DOMRect)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('ProductWall', () => {
  it('tilts toward the pointer inside the brand side, eases back once it leaves, and stops animating when settled', () => {
    const { container } = render(
      <div className="login-brand-side">
        <ProductWall org="Acme" person="Ana" entering={false} />
      </div>,
    )
    const tilted = () => [...container.querySelectorAll<HTMLElement>('*')].find((el) => el.style.getPropertyValue('--tilt-y'))

    move(90, 10)
    expect(frames).toHaveLength(1)
    move(80, 20) // a frame is already queued, so no second one
    expect(frames).toHaveLength(1)
    flushFrame()
    expect(tilted()?.style.getPropertyValue('--tilt-y')).not.toBe('0.00deg')
    expect(frames).toHaveLength(1) // still easing

    move(500, 500) // outside: aim back at the middle
    for (let i = 0; i < 400 && frames.length > 0; i++) flushFrame()
    expect(frames).toHaveLength(0)
  })

  it('measures the wall itself when it is not inside the brand side', () => {
    const { container } = render(<ProductWall org="Acme" person="Ana" entering />)
    move(50, 50)
    flushFrame()
    expect(wallOf(container)).toBeTruthy()
    expect(HTMLElement.prototype.getBoundingClientRect).toHaveBeenCalled()
  })

  it('stays still for someone who prefers reduced motion', () => {
    vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: true } as MediaQueryList)
    render(<ProductWall org="Acme" person="Ana" entering={false} />)
    move(50, 50)
    expect(frames).toHaveLength(0)
  })
})
