import type { MetricName } from '@/api/telemetry'

/**
 * requestRate is per second, errorRate a 0-1 ratio, and latency in seconds; each is shown with its unit. A request
 * rate under one a second reads per minute, so a quiet service never shows "0.00 req/s" while requests arrive.
 * `reference` picks that unit for a whole axis, from its top value, so one chart never mixes req/min and req/s.
 */
export function formatMetric(metric: MetricName, value: number, reference = value) {
  switch (metric) {
    case 'requestRate': {
      if (reference < 1) {
        const perMinute = value * 60
        if (perMinute === 0) return '0 req/min'
        return `${perMinute < 10 ? perMinute.toFixed(1) : Math.round(perMinute)} req/min`
      }
      return `${value < 10 ? value.toFixed(2) : Math.round(value)} req/s`
    }
    case 'errorRate':
      return `${(value * 100).toFixed(value < 0.1 ? 2 : 1)}%`
    default: {
      const ms = value * 1000
      return `${ms < 10 ? ms.toFixed(1) : Math.round(ms)} ms`
    }
  }
}

/**
 * The top of a chart's scale: the peak rounded up to 1, 2, 2.5 or 5 times a power of ten, so the axis reads in
 * round numbers and a steady line sits below the top instead of on it. An error rate never goes past 100%.
 */
export function axisTop(metric: MetricName, peak: number) {
  if (!(peak > 0)) return 1
  const base = 10 ** Math.floor(Math.log10(peak))
  const top = [1, 2, 2.5, 5, 10].map((step) => Number((step * base).toPrecision(3))).find((step) => step >= peak) ?? 10 * base
  return metric === 'errorRate' ? Math.min(top, 1) : top
}
