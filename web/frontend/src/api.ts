export interface DateProcessing {
  event_date: string
  status: 'processed' | 'processed_empty' | 'processed_no_accepted' | 'not_processed' | 'outside_source'
  input_rows: number
  accepted_rows: number
  quarantined_rows: number
  gross_sales_gbp: string | null
  cancellation_amount_gbp: string | null
  net_sales_gbp: string | null
}

export interface OverviewResponse {
  source: {
    data_start_date: string
    data_end_date_exclusive: string
    latest_committed_event_date: string | null
    latest_committed_window_start: string | null
    committed_window_count: number
  }
  filters: {
    start_date: string | null
    end_date_exclusive: string | null
    stock_codes: string[]
    country_names: string[]
  }
  metrics: {
    eligible_transaction_lines: number
    signed_amount_gbp: string
    gross_sales_gbp: string
    cancellation_amount_gbp: string
    net_sales_gbp: string
    qualifying_orders: number
    identified_customers: number
    unknown_customer_sale_lines: number
    cancellation_invoices: number
    dq11_review_lines: number
    dq11_unknown_lines: number
  }
  date_processing: DateProcessing[] | null
}

export interface OverviewFilters {
  startDate: string
  endDateExclusive: string
}

export async function fetchOverview(
  filters?: OverviewFilters,
  fetcher: typeof fetch = fetch,
): Promise<OverviewResponse> {
  const query = new URLSearchParams()
  if (filters) {
    query.set('start_date', filters.startDate)
    query.set('end_date', filters.endDateExclusive)
  }
  const suffix = query.size ? `?${query.toString()}` : ''
  const response = await fetcher(`/api/v1/analytics/overview${suffix}`, {
    headers: { Accept: 'application/json' },
  })
  const body = await response.json().catch(() => null) as
    | OverviewResponse
    | { error?: { message?: string } }
    | null
  if (!response.ok) {
    const message = body && 'error' in body ? body.error?.message : undefined
    throw new Error(message || `Analytics service returned HTTP ${response.status}.`)
  }
  if (!body || !('metrics' in body) || !body.source) {
    throw new Error('The analytics service returned an incomplete overview response.')
  }
  return body
}

export function addOneDay(value: string): string {
  const [year, month, day] = value.split('-').map(Number)
  const utc = new Date(Date.UTC(year, month - 1, day + 1))
  return `${utc.getUTCFullYear()}-${String(utc.getUTCMonth() + 1).padStart(2, '0')}-${String(utc.getUTCDate()).padStart(2, '0')}`
}

export function formatGbp(amount: string): string {
  const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(amount)
  if (!match) return `£${amount}`
  const [, sign, whole, fraction = '00'] = match
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  return `£${sign}${grouped}.${fraction.slice(0, 2).padEnd(2, '0')}`
}

export function formatDate(value: string): string {
  const [year, month, day] = value.split('-').map(Number)
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)))
}
