import { createApp, nextTick } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../src/App.vue'
import { apiResponse, overviewFixture } from './fixtures'
import type { OverviewResponse } from '../src/api'

async function settle() {
  for (let i = 0; i < 8; i += 1) {
    await Promise.resolve()
    await nextTick()
  }
}

function renderDashboard() {
  const host = document.createElement('div')
  document.body.append(host)
  const app = createApp(App)
  app.mount(host)
  return {
    host,
    unmount() { app.unmount(); host.remove() },
    text() { return host.textContent ?? '' },
    input(label: string) {
      const element = host.querySelector<HTMLInputElement>(`input[aria-label="${label}"]`)
      if (!element) throw new Error(`Missing input: ${label}`)
      return element
    },
    button(selector: string) {
      const element = host.querySelector<HTMLButtonElement>(selector)
      if (!element) throw new Error(`Missing button: ${selector}`)
      return element
    },
    metric(label: string) {
      const card = [...host.querySelectorAll<HTMLElement>('.metric-card')]
        .find(element => element.textContent?.includes(label))
      if (!card) throw new Error(`Missing metric card: ${label}`)
      return card.textContent ?? ''
    },
  }
}

function setDate(input: HTMLInputElement, value: string) {
  input.value = value
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

function setText(input: HTMLInputElement, value: string) {
  input.value = value
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

describe('overview dashboard', () => {
  beforeEach(() => vi.stubGlobal('fetch', vi.fn()))

  it('renders warehouse figures, distinct-customer total and unprocessed status', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
    const page = renderDashboard()
    await settle()
    expect(page.metric('Gross sales')).toContain('£117,866.01')
    expect(page.metric('Net sales')).toContain('£115,936.62')
    expect(page.metric('Orders')).toContain('234')
    expect(page.metric('Identified customers')).toContain('182')
    expect(page.metric('DQ11-clear transaction lines')).toContain('6,500')
    expect(page.text()).toContain('3 Dec 2009')
    expect(page.text()).toContain('Not processed')
    expect(page.text()).toContain('not shown as zero sales')
    expect(fetch).toHaveBeenCalledTimes(2)
    page.unmount()
  })

  it('refetches with changed date boundaries', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse({
        ...overviewFixture,
        filters: { ...overviewFixture.filters, start_date: '2009-12-02', end_date_exclusive: '2009-12-03' },
        metrics: { ...overviewFixture.metrics, eligible_transaction_lines: 3277, net_sales_gbp: '62763.5900', identified_customers: 94 },
        date_processing: [overviewFixture.date_processing![1]],
      }))
    const page = renderDashboard()
    await settle()
    setDate(page.input('Start date'), '2009-12-02')
    setDate(page.input('Exclusive end date'), '2009-12-03')
    page.button('.apply-button').click()
    await settle()
    expect(fetch).toHaveBeenCalledTimes(3)
    expect(vi.mocked(fetch).mock.calls[2][0]).toBe('/api/v1/analytics/overview?start_date=2009-12-02&end_date=2009-12-03')
    expect(page.metric('Net sales')).toContain('£62,763.59')
    expect(page.metric('Identified customers')).toContain('94')
    page.unmount()
  })

  it('applies and resets the shared date and product filters', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
    const page = renderDashboard()
    await settle()
    setDate(page.input('Start date'), '2009-12-02')
    setDate(page.input('Exclusive end date'), '2009-12-03')
    setText(page.input('Product code'), '85123A')
    page.button('.apply-button').click()
    await settle()
    expect(vi.mocked(fetch).mock.calls[2][0]).toBe('/api/v1/analytics/overview?start_date=2009-12-02&end_date=2009-12-03&stock_code=85123A')

    page.button('.reset-button').click()
    await settle()
    expect(vi.mocked(fetch).mock.calls[3][0]).toBe('/api/v1/analytics/overview?start_date=2009-12-01&end_date=2009-12-04')
    expect(page.input('Product code').value).toBe('')
    page.unmount()
  })

  it('keeps the overview daily chart totals consistent with filtered KPI cards and Reset', async () => {
    const filtered: OverviewResponse = {
      ...overviewFixture,
      filters: { ...overviewFixture.filters, start_date: '2009-12-01', end_date_exclusive: '2009-12-04', stock_codes: ['85123A'] },
      metrics: { ...overviewFixture.metrics, eligible_transaction_lines: 38, gross_sales_gbp: '2656.4100', net_sales_gbp: '2653.4600' },
      date_processing: [
        { event_date: '2009-12-01', status: 'processed', input_rows: 3223, accepted_rows: 3223, quarantined_rows: 0, gross_sales_gbp: '702.4200', cancellation_amount_gbp: '2.9500', net_sales_gbp: '699.4700' },
        { event_date: '2009-12-02', status: 'processed', input_rows: 3277, accepted_rows: 3277, quarantined_rows: 0, gross_sales_gbp: '1953.9900', cancellation_amount_gbp: '0.0000', net_sales_gbp: '1953.9900' },
        { event_date: '2009-12-03', status: 'not_processed', input_rows: 0, accepted_rows: 0, quarantined_rows: 0, gross_sales_gbp: null, cancellation_amount_gbp: null, net_sales_gbp: null },
      ],
    }
    vi.mocked(fetch)
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
      .mockResolvedValueOnce(apiResponse(filtered))
      .mockResolvedValueOnce(apiResponse(overviewFixture))
    const page = renderDashboard()
    await settle()
    setText(page.input('Product code'), '85123A')
    page.button('.apply-button').click()
    await settle()
    expect(page.metric('Gross sales')).toContain('£2,656.41')
    expect(page.metric('Net sales')).toContain('£2,653.46')
    expect([...page.host.querySelectorAll('.gross-bar title')].map(node => node.textContent)).toEqual([
      'Gross sales: £702.4200', 'Gross sales: £1953.9900',
    ])
    expect([...page.host.querySelectorAll('.net-bar title')].map(node => node.textContent)).toEqual([
      'Net sales: £699.4700', 'Net sales: £1953.9900',
    ])

    page.button('.reset-button').click()
    await settle()
    expect(page.metric('Gross sales')).toContain('£117,866.01')
    expect(page.metric('Net sales')).toContain('£115,936.62')
    expect([...page.host.querySelectorAll('.gross-bar title')].map(node => node.textContent)).toEqual([
      'Gross sales: £54513.5000', 'Gross sales: £63352.5100',
    ])
    page.unmount()
  })

  it('rejects invalid product input without sending a request', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(apiResponse(overviewFixture)).mockResolvedValueOnce(apiResponse(overviewFixture))
    const page = renderDashboard()
    await settle()
    setText(page.input('Product code'), 'x'.repeat(65))
    page.button('.apply-button').click()
    await settle()
    expect(page.host.querySelector('[role="alert"]')?.textContent).toContain('1 to 64 printable characters')
    expect(fetch).toHaveBeenCalledTimes(2)
    page.unmount()
  })

  it('propagates one applied product filter across overview and all analytics pages', async () => {
    vi.mocked(fetch).mockImplementation(async input => {
      const url = String(input)
      let body: unknown = overviewFixture
      if (url.includes('/sales-trend')) body = { metric: 'net_sales_gbp', granularity: 'day', currency: 'GBP', start_date: '2009-12-01', end_date_exclusive: '2009-12-04', points: [] }
      if (url.includes('/top-products')) body = { measure: 'units', measure_label: 'Sale units', currency: 'GBP', start_date: '2009-12-01', end_date_exclusive: '2009-12-04', products: [] }
      if (url.includes('/countries')) body = { currency: 'GBP', scope_label: 'customer_country', start_date: '2009-12-01', end_date_exclusive: '2009-12-04', countries: [] }
      if (url.includes('/cancellations')) body = { currency: 'GBP', start_date: '2009-12-01', end_date_exclusive: '2009-12-04', metrics: { cancellation_invoices: 0, eligible_invoices: 0, cancellation_signed_gbp: '0.0000', cancellation_amount_gbp: '0.0000', cancellation_invoice_share_percent: null }, coverage: { processed: 2, processed_empty: 0, processed_no_accepted: 0, not_processed: 1, outside_source: 0 } }
      return { ok: true, status: 200, json: async () => body } as Response
    })
    const page = renderDashboard()
    await settle()
    setText(page.input('Product code'), '85123A')
    page.button('.apply-button').click()
    await settle()
    for (const [hash, path] of [['sales', '/sales-trend'], ['products', '/top-products'], ['countries', '/countries'], ['cancellations', '/cancellations']] as const) {
      page.host.querySelector<HTMLAnchorElement>(`.nav-link[href="#${hash}"]`)?.click()
      await settle()
      expect(vi.mocked(fetch).mock.calls.map(([url]) => String(url)).some(url => url.includes(path) && url.includes('stock_code=85123A'))).toBe(true)
      if (hash === 'products') expect(page.text()).toContain('No eligible product sales in this range')
    }
    const overviewRequest = vi.mocked(fetch).mock.calls.map(([url]) => String(url)).find(url => url.startsWith('/api/v1/analytics/overview?') && url.includes('stock_code='))
    expect(overviewRequest).toContain('stock_code=85123A')
    page.unmount()
  })

  it('displays a service failure message', async () => {
    vi.mocked(fetch).mockResolvedValueOnce({
      ok: false,
      status: 503,
      json: async () => ({ error: { message: 'Warehouse is unavailable.' } }),
    } as Response)
    const page = renderDashboard()
    await settle()
    expect(page.host.querySelector('[role="alert"]')?.textContent).toContain('Warehouse is unavailable.')
    page.unmount()
  })

  it('distinguishes a processed empty day from a date not processed', async () => {
    const empty = {
      ...overviewFixture,
      date_processing: [{
        event_date: '2009-12-03', status: 'processed_empty' as const,
        input_rows: 0, accepted_rows: 0, quarantined_rows: 0,
        gross_sales_gbp: '0.0000', cancellation_amount_gbp: '0.0000', net_sales_gbp: '0.0000',
      }],
    }
    vi.mocked(fetch).mockResolvedValueOnce(apiResponse(empty)).mockResolvedValueOnce(apiResponse(empty))
    const page = renderDashboard()
    await settle()
    expect(page.text()).toContain('Processed · no source rows')
    expect(page.text()).not.toContain('Not processed')
    page.unmount()
  })
})
