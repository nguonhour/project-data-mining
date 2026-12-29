import { describe, expect, it, vi } from 'vitest'
import { addOneDay, fetchOverview, formatGbp } from '../src/api'
import { apiResponse, overviewFixture } from './fixtures'

describe('overview API client', () => {
  it('sends inclusive start and exclusive end through same-origin API', async () => {
    const fetcher = vi.fn().mockResolvedValue(apiResponse(overviewFixture))
    await fetchOverview({ startDate: '2009-12-01', endDateExclusive: '2009-12-03' }, fetcher)
    expect(fetcher).toHaveBeenCalledWith(
      '/api/v1/analytics/overview?start_date=2009-12-01&end_date=2009-12-03',
      expect.objectContaining({ headers: { Accept: 'application/json' } }),
    )
  })

  it('keeps four-place money strings exact while formatting for display', () => {
    expect(overviewFixture.metrics.net_sales_gbp).toBe('115936.6200')
    expect(formatGbp(overviewFixture.metrics.net_sales_gbp)).toBe('£115,936.62')
    expect(formatGbp('-1929.3900')).toBe('£-1,929.39')
  })

  it('uses UTC date math for exclusive day boundaries', () => {
    expect(addOneDay('2009-12-31')).toBe('2010-01-01')
  })

  it('shows a meaningful service error instead of fake data', async () => {
    const failed = vi.fn().mockResolvedValue({
      ok: false,
      status: 503,
      json: async () => ({ error: { message: 'Analytical data is temporarily unavailable.' } }),
    })
    await expect(fetchOverview(undefined, failed)).rejects.toThrow('Analytical data is temporarily unavailable.')
  })
})
