import type { ServiceMap } from '@/api/serviceMap'

export const NODE_WIDTH = 212
export const NODE_HEIGHT = 64
const COLUMN_GAP = 104
const ROW_GAP = 26
const PAD = 24

const LOOP_GAP = 10

type Node = ServiceMap['nodes'][number]
export type Placed = Node & { x: number; y: number }
/** Where a link that closes a loop runs back: its own lane below the rows, and its own track between columns. */
export type Loop = { lane: number; track: number }

/**
 * The links that close a loop (A calls B and B calls A). A depth-first walk from every service finds them: a link
 * back to a service still on the walk's path closes one. Without them the links form no loop, so columns exist.
 */
function linksClosingALoop(map: ServiceMap): Set<string> {
  const calls = new Map<number, number[]>()
  for (const edge of map.edges) calls.set(edge.from, [...(calls.get(edge.from) ?? []), edge.to])
  const onPath = new Set<number>()
  const seen = new Set<number>()
  const closing = new Set<string>()
  const walk = (id: number) => {
    seen.add(id)
    onPath.add(id)
    for (const next of calls.get(id) ?? []) {
      if (onPath.has(next)) closing.add(`${id}-${next}`)
      else if (!seen.has(next)) walk(next)
    }
    onPath.delete(id)
  }
  for (const node of map.nodes) if (!seen.has(node.id)) walk(node.id)
  return closing
}

/**
 * Columns by how deep a service sits in the call chain: services nothing depends on sit on the left, and each
 * service sits one column right of the deepest service that depends on it, so every link runs left to right,
 * from a service to what it calls. The one exception is a link that closes a loop: it runs back, right to left,
 * and {@link linkPath} draws it round the services. Within a column, services sit near the ones that call them.
 */
export function layout(map: ServiceMap): { nodes: Placed[]; width: number; height: number; loops: Map<string, Loop> } {
  const closing = linksClosingALoop(map)
  const callers = new Map<number, number[]>()
  for (const edge of map.edges) {
    if (!closing.has(`${edge.from}-${edge.to}`)) callers.set(edge.to, [...(callers.get(edge.to) ?? []), edge.from])
  }
  const column = new Map<number, number>()
  const columnOf = (id: number): number => {
    const known = column.get(id)
    if (known !== undefined) return known
    const above = callers.get(id) ?? []
    const value = above.length === 0 ? 0 : 1 + Math.max(...above.map(columnOf))
    column.set(id, value)
    return value
  }
  const columns: Node[][] = []
  for (const node of map.nodes) (columns[columnOf(node.id)] ??= []).push(node)

  const row = new Map<number, number>()
  const placed: Placed[] = []
  let rows = 0
  columns.forEach((nodes = [], index) => {
    const mean = (node: Node) => {
      const rowsAbove = (callers.get(node.id) ?? []).map((caller) => row.get(caller)).filter((value) => value !== undefined)
      return rowsAbove.length === 0 ? Infinity : rowsAbove.reduce((sum, value) => sum + value, 0) / rowsAbove.length
    }
    nodes
      .toSorted((a, b) => mean(a) - mean(b) || a.name.localeCompare(b.name))
      .forEach((node, position) => {
        row.set(node.id, position)
        placed.push({ ...node, x: PAD + index * (NODE_WIDTH + COLUMN_GAP), y: PAD + position * (NODE_HEIGHT + ROW_GAP) })
        rows = Math.max(rows, position + 1)
      })
  })
  const columnCount = Math.max(1, columns.length)
  const rowsHeight = 2 * PAD + Math.max(1, rows) * NODE_HEIGHT + Math.max(0, rows - 1) * ROW_GAP
  // Below every row, where no link that runs left to right goes, so a loop is never mistaken for one. Each link
  // back gets a lane and a track of its own, so two separate loops never share a line and look joined.
  const loops = new Map<string, Loop>()
  ;[...closing].forEach((key, index) => loops.set(key, { lane: rowsHeight - PAD + ROW_GAP / 2 + index * LOOP_GAP, track: index }))
  return {
    nodes: placed,
    width: 2 * PAD + columnCount * NODE_WIDTH + (columnCount - 1) * COLUMN_GAP,
    height: rowsHeight + Math.max(0, closing.size - 1) * LOOP_GAP,
    loops,
  }
}

/**
 * The path of a link, from the right edge of the caller to the left edge of what it calls. A link to the next
 * column is one curve; a longer one runs along the gap between rows, so it never crosses a service in between.
 * A link that closes a loop runs back: it leaves to the right, drops between the columns to its lane below every
 * row, runs left and comes up to arrive from the left like every other link, so it never crosses a service either.
 */
export function linkPath(from: Placed, to: Placed, loop?: Loop) {
  const [x1, y1, x2, y2] = [from.x + NODE_WIDTH, from.y + NODE_HEIGHT / 2, to.x, to.y + NODE_HEIGHT / 2]
  const bend = COLUMN_GAP / 4
  if (x2 <= from.x) {
    const lane = loop?.lane ?? Math.max(from.y, to.y) + NODE_HEIGHT + ROW_GAP / 2
    // Turns stay inside the padding, so a loop into the first column is not cut off at the edge; each track sits
    // a few pixels further in, so two loops between the same columns keep apart.
    const shift = ((loop?.track ?? 0) % 3) * 4
    const [right, left, r] = [x1 + PAD - 6 - shift, x2 - (PAD - 6) + shift, 6]
    return [
      `M ${x1} ${y1} L ${right - r} ${y1} Q ${right} ${y1}, ${right} ${y1 + r}`,
      `L ${right} ${lane - r} Q ${right} ${lane}, ${right - r} ${lane}`,
      `L ${left + r} ${lane} Q ${left} ${lane}, ${left} ${lane - r}`,
      `L ${left} ${y2 + r} Q ${left} ${y2}, ${left + r} ${y2} L ${x2} ${y2}`,
    ].join(' ')
  }
  if (x2 - x1 <= COLUMN_GAP) return `M ${x1} ${y1} C ${x1 + 2 * bend} ${y1}, ${x2 - 2 * bend} ${y2}, ${x2} ${y2}`
  const lane = y2 > y1 ? from.y + NODE_HEIGHT + ROW_GAP / 2 : from.y - ROW_GAP / 2
  const [a, b] = [x1 + 2 * bend, x2 - 2 * bend]
  return `M ${x1} ${y1} C ${x1 + bend} ${y1}, ${a - bend} ${lane}, ${a} ${lane} L ${b} ${lane} C ${b + bend} ${lane}, ${x2 - bend} ${y2}, ${x2} ${y2}`
}
