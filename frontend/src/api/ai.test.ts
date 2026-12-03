import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockFetch } from '@/test/fetchMock'
import { decideSuggestedAction, runInvestigation } from './ai'

const investigation = {
  id: 12,
  summary: 'Checkout errors rose after the 10:05 deploy.',
  hypotheses: [{ rank: 1, title: 'Bad deploy', confidence: 0.8, evidence: [{ kind: 'deploy', text: 'v2.3 at 10:05' }] }],
  suggestedActions: [{ id: 5, text: 'Roll back v2.3', decision: null, decidedBy: null, decidedAt: null }],
  createdAt: '2026-11-20T10:10:00Z',
}

afterEach(() => vi.unstubAllGlobals())

describe('AI investigation requests', () => {
  it('starts an investigation with a POST and returns the parsed result', async () => {
    const fetchMock = mockFetch({ 'POST /api/incidents/7/investigations': { status: 201, body: investigation } })

    const result = await runInvestigation(7)

    expect(result.suggestedActions[0].text).toBe('Roll back v2.3')
    expect(fetchMock).toHaveBeenCalledWith('/api/incidents/7/investigations', expect.objectContaining({ method: 'POST' }))
  })

  it('records a decision on a suggested action', async () => {
    const fetchMock = mockFetch({ 'POST /api/investigations/12/actions/5/decision': { body: {} } })

    await decideSuggestedAction(12, 5, 'REJECTED')

    const [, init] = fetchMock.mock.calls[0]
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({ decision: 'REJECTED' })
  })
})
