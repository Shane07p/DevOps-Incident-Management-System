import { describe, expect, it } from 'vitest'
import { axisTop, formatMetric } from './formatMetric'

describe('formatMetric', () => {
  it('shows a slow request rate per minute, so it never reads 0.00 req/s while requests arrive', () => {
    expect(formatMetric('requestRate', 0.02)).toBe('1.2 req/min')
    expect(formatMetric('requestRate', 0.005)).toBe('0.3 req/min')
    expect(formatMetric('requestRate', 0.25)).toBe('15 req/min')
    expect(formatMetric('requestRate', 0)).toBe('0 req/min')
  })

  it('keeps req/s from one request a second up', () => {
    expect(formatMetric('requestRate', 2.5)).toBe('2.50 req/s')
    expect(formatMetric('requestRate', 18)).toBe('18 req/s')
  })

  it('labels an axis in the unit of its top value, so one chart never mixes req/min and req/s', () => {
    expect(formatMetric('requestRate', 0.01, 0.02)).toBe('0.6 req/min')
    expect(formatMetric('requestRate', 1, 2)).toBe('1.00 req/s')
  })
})

describe('latency', () => {
  it('shows a tenth of a millisecond under 10 ms, so an axis at 2.5 ms never reads 3 ms', () => {
    expect(formatMetric('latencyP50', 0.0025)).toBe('2.5 ms')
    expect(formatMetric('latencyP95', 0.005)).toBe('5.0 ms')
    expect(formatMetric('latencyP95', 0.0476)).toBe('48 ms')
    expect(formatMetric('latencyP95', 0.905)).toBe('905 ms')
  })
})

describe('axisTop', () => {
  it('rounds the peak up to 1, 2, 2.5 or 5 times a power of ten', () => {
    expect(axisTop('requestRate', 0.017)).toBe(0.02)
    expect(axisTop('latencyP95', 0.0476)).toBe(0.05)
    expect(axisTop('latencyP95', 2.6)).toBe(5)
    expect(axisTop('requestRate', 18)).toBe(20)
  })

  it('never puts an error rate above 100%, and gives an empty chart a scale', () => {
    expect(axisTop('errorRate', 0.75)).toBe(1)
    expect(axisTop('errorRate', 0.03)).toBe(0.05)
    expect(axisTop('requestRate', 0)).toBe(1)
  })
})
