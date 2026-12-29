import { createApp, nextTick } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../src/App.vue'
import { apiResponse, overviewFixture } from './fixtures'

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
