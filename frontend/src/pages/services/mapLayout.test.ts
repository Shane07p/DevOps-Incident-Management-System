import { describe, expect, it } from 'vitest'
import type { ServiceMap } from '@/api/serviceMap'
import { layout, linkPath, NODE_HEIGHT, NODE_WIDTH, type Placed } from './mapLayout'

const service = (id: number, name: string): ServiceMap['nodes'][number] => ({ id, name, criticality: 'HIGH', health: 'UNKNOWN' })

// The map from the bug report: checkout and payments depend on each other, search on nothing.
const loop: ServiceMap = {
  nodes: [service(1, 'payments'), service(2, 'checkout'), service(3, 'search')],
  edges: [
    { from: 2, to: 1 },
    { from: 1, to: 2 },
  ],
}

const placedBy = (nodes: Placed[]) => (name: string) => nodes.find((node) => node.name === name)!

// The y of every point a path names, in order (each point is an "x y" pair).
const ysOf = (path: string) => (path.match(/-?\d+(\.\d+)?/g) ?? []).map(Number).filter((_, index) => index % 2 === 1)

describe('service map layout', () => {
  it('starts a loop in the first column, its two services in neighbouring columns', () => {
    const at = placedBy(layout(loop).nodes)

    expect(at('payments').x).toBe(at('search').x)
    expect(at('checkout').x).toBeGreaterThan(at('payments').x)
  })

  it('draws the link back below every service, never through one', () => {
    const { nodes, loops } = layout(loop)
    const at = placedBy(nodes)
    // payments sits left of checkout, so checkout → payments is the link that runs right to left.
    const [from, to] = [at('checkout'), at('payments')]

    const back = loops.get('2-1')!
    const path = linkPath(from, to, back)

    expect(path.startsWith(`M ${from.x + NODE_WIDTH} ${from.y + NODE_HEIGHT / 2} `)).toBe(true)
    expect(path.endsWith(` ${to.x} ${to.y + NODE_HEIGHT / 2}`)).toBe(true)
    expect(Math.max(...ysOf(path))).toBe(back.lane)
    expect(back.lane).toBeGreaterThan(Math.max(...nodes.map((node) => node.y + NODE_HEIGHT)))
  })

  it('keeps every link outside a loop running left to right', () => {
    const map: ServiceMap = {
      nodes: [service(1, 'Payments'), service(2, 'Checkout'), service(3, 'Storefront'), service(5, 'Ledger'), service(6, 'Audit')],
      edges: [
        { from: 3, to: 2 },
        { from: 2, to: 1 },
        { from: 3, to: 1 },
        { from: 5, to: 6 },
        { from: 6, to: 5 },
      ],
    }
    const at = placedBy(layout(map).nodes)

    expect(at('Storefront').x).toBeLessThan(at('Checkout').x)
    expect(at('Checkout').x).toBeLessThan(at('Payments').x)
    expect(at('Ledger').x).not.toBe(at('Audit').x)
  })
})

describe('two separate loops', () => {
  // Their links back used to share one lane, so two unrelated loops looked like one (review of #315).
  it('each get their own lane and track, and the map grows to fit them', () => {
    const map: ServiceMap = {
      nodes: [service(1, 'A'), service(2, 'B'), service(3, 'C'), service(4, 'D')],
      edges: [
        { from: 1, to: 2 },
        { from: 2, to: 1 },
        { from: 3, to: 4 },
        { from: 4, to: 3 },
      ],
    }
    const single = layout({ nodes: map.nodes.slice(0, 2), edges: map.edges.slice(0, 2) })
    const { nodes, loops, height } = layout(map)
    const at = placedBy(nodes)
    const [first, second] = [loops.get('2-1')!, loops.get('4-3')!]

    expect(first.lane).not.toBe(second.lane)
    expect(first.track).not.toBe(second.track)
    expect(Math.max(...ysOf(linkPath(at('B'), at('A'), first)))).not.toBe(Math.max(...ysOf(linkPath(at('D'), at('C'), second))))
    expect(Math.max(first.lane, second.lane)).toBeLessThan(height)
    expect(height).toBeGreaterThan(single.height)
  })
})
