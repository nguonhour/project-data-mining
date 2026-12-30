import { createApp, h, nextTick, reactive } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import CancellationsPage from '../src/components/CancellationsPage.vue'
import type { CancellationsResponse } from '../src/api'

const fixture: CancellationsResponse = {
  currency: 'GBP', start_date: '2010-01-04', end_date_exclusive: '2010-01-06',
  metrics: {
    cancellation_invoices: 1, eligible_invoices: 3, cancellation_signed_gbp: '-10.0000',
    cancellation_amount_gbp: '10.0000', cancellation_invoice_share_percent: '33.3333',
  },
  coverage: { processed: 1, processed_empty: 0, processed_no_accepted: 0, not_processed: 1, outside_source: 0 },
}

const cleanups: (() => void)[] = []
afterEach(() => {
  cleanups.splice(0).forEach(cleanup => cleanup())
  vi.unstubAllGlobals()
})

function render() {
  const filters = reactive({ startDate: fixture.start_date, endDateExclusive: fixture.end_date_exclusive })
  const host = document.createElement('div')
  document.body.append(host)
  // Mount a wrapper so changes to the selected dates become component prop updates.
  const wrapper = createApp({ setup: () => () => h(CancellationsPage, { ...filters }) })
  wrapper.mount(host)
  cleanups.push(() => { wrapper.unmount(); host.remove() })
  return { host, filters }
}

async function settle() {
  for (let i = 0; i < 8; i += 1) {
    await Promise.resolve()
    await nextTick()
  }
}

function response(body: CancellationsResponse) {
  return { ok: true, json: async () => body }
}

describe('cancellation analytics', () => {
  it('renders the TC22 numerator, denominator, signed amounts and partial coverage', async () => {
    const fetcher = vi.fn().mockResolvedValue(response(fixture))
    vi.stubGlobal('fetch', fetcher)
    const { host, filters } = render()
    expect(host.textContent).toContain('Loading cancellation analytics')
    await settle()
    expect(host.textContent).toContain('£10.0000')
    expect(host.textContent).toContain('£-10.0000')
    expect(host.textContent).toContain('1 of 3 eligible invoice IDs')
    expect(host.textContent).toContain('Partially processed range')
    expect(host.querySelector('svg')?.getAttribute('aria-label')).toContain('33.3333%')
    expect(fetcher.mock.calls[0][0]).toBe('/api/v1/analytics/cancellations?start_date=2010-01-04&end_date=2010-01-06')
    filters.endDateExclusive = '2010-01-05'
    await settle()
    expect(fetcher.mock.calls[1][0]).toContain('end_date=2010-01-05')
  })

  it.each([true, false])('distinguishes an empty committed day from an unprocessed day (committed=%s)', async (committed) => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({
      ...fixture,
      metrics: {
        cancellation_invoices: 0, eligible_invoices: 0, cancellation_signed_gbp: '0.0000',
        cancellation_amount_gbp: '0.0000', cancellation_invoice_share_percent: null,
      },
      coverage: { ...fixture.coverage, processed: 0, processed_empty: Number(committed), not_processed: Number(!committed) },
    })))
    const { host } = render()
    await settle()
    expect(host.textContent).toContain(committed ? 'Processed empty' : 'No committed dates')
    expect(host.textContent).toContain(committed ? 'Share unavailable' : 'Not processed')
    expect(host.querySelector('svg')).toBeNull()
    expect(host.textContent?.includes('£0.0000')).toBe(committed)
  })

  it('shows an API failure and retries without stale metrics', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValueOnce(new Error('Warehouse unavailable'))
      .mockResolvedValueOnce(response(fixture)))
    const { host } = render()
    await settle()
    expect(host.querySelector('[role=alert]')?.textContent).toContain('Warehouse unavailable')
    expect(host.textContent).not.toContain('33.3333%')
    host.querySelector('button')?.click()
    await settle()
    expect(host.textContent).toContain('33.3333%')
  })
})
