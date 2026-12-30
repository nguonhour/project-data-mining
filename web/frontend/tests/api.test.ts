import { describe, expect, it, vi } from 'vitest'
import { addOneDay, fetchCountries, fetchOverview, fetchTopProducts, fetchTrend, formatGbp } from '../src/api'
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

  it('requests daily and monthly trends with the selected half-open date range', async () => {
    const fetcher = vi.fn().mockResolvedValue(apiResponse(overviewFixture))
    await fetchTrend({ startDate: '2009-12-01', endDateExclusive: '2009-12-03' }, 'month', 'gross_sales_gbp', fetcher)
    expect(fetcher.mock.calls[0][0]).toBe('/api/v1/analytics/sales-trend?start_date=2009-12-01&end_date=2009-12-03&granularity=month&metric=gross_sales_gbp')
  })

  it('requests bounded product rankings and customer-country results', async () => {
    const fetcher = vi.fn().mockResolvedValue(apiResponse(overviewFixture))
    await fetchTopProducts({ startDate: '2009-12-01', endDateExclusive: '2009-12-03' }, 'amount', 5, fetcher)
    await fetchCountries({ startDate: '2009-12-01', endDateExclusive: '2009-12-03' }, 25, fetcher)
    expect(fetcher.mock.calls[0][0]).toContain('/api/v1/analytics/top-products?start_date=2009-12-01&end_date=2009-12-03&measure=amount&limit=5')
    expect(fetcher.mock.calls[1][0]).toContain('/api/v1/analytics/countries?start_date=2009-12-01&end_date=2009-12-03&limit=25')
  })
})
