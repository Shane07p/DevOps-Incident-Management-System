import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockFetch } from '@/test/fetchMock'
import { checkDuplicateIncident } from './similarIncidents'

afterEach(() => vi.unstubAllGlobals())

describe('checkDuplicateIncident', () => {
  it('does not ask the server about a title shorter than three characters', async () => {
    const fetchMock = mockFetch({})

    await expect(checkDuplicateIncident({ title: '  ab  ' })).resolves.toBeNull()
    await expect(checkDuplicateIncident({ title: '   ' })).resolves.toBeNull()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('sends the trimmed title and the service', async () => {
    const fetchMock = mockFetch({
      'GET /api/incidents/duplicate-check': { body: { duplicate: true, incident: { id: 3, reference: 'INC-3', title: 'Checkout down' } } },
    })

    await expect(checkDuplicateIncident({ title: ' Checkout down ', serviceId: 4 })).resolves.toMatchObject({ reference: 'INC-3' })
    expect(fetchMock).toHaveBeenCalledWith('/api/incidents/duplicate-check?title=Checkout+down&serviceId=4', expect.anything())
  })
})
