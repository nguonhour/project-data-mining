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
  stockCode?: string
}

export interface TrendPoint {
  period_start: string
  status: 'processed' | 'processed_empty' | 'processed_no_accepted' | 'not_processed' | 'outside_source' | 'partially_processed'
  amount_gbp: string | null
  processed_dates: number
  unprocessed_dates: number
}
export interface TrendResponse {
  metric: 'gross_sales_gbp' | 'net_sales_gbp'
  granularity: 'day' | 'month'
  currency: 'GBP'
  start_date: string
  end_date_exclusive: string
  points: TrendPoint[]
}
export interface ProductPoint { rank: number; stock_code: string; description: string | null; sale_units: number; gross_sales_gbp: string }
export interface ProductsResponse { measure: 'units' | 'amount'; measure_label: string; currency: 'GBP'; start_date: string; end_date_exclusive: string; products: ProductPoint[] }
export interface CountryPoint { country_name: string; eligible_lines: number; net_sales_gbp: string }
export interface CountriesResponse { currency: 'GBP'; scope_label: 'customer_country'; start_date: string; end_date_exclusive: string; countries: CountryPoint[] }

export interface CancellationsResponse {
  currency: 'GBP'
  start_date: string
  end_date_exclusive: string
  metrics: {
    cancellation_invoices: number
    eligible_invoices: number
    cancellation_signed_gbp: string
    cancellation_amount_gbp: string
    cancellation_invoice_share_percent: string | null
  }
  coverage: Record<DateProcessing['status'], number>
}

async function getJson<T>(path: string, fetcher: typeof fetch = fetch): Promise<T> {
  const response = await fetcher(path, { headers: { Accept: 'application/json' } })
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const objectBody = typeof body === 'object' && body !== null ? body as { error?: { message?: string } } : null
    const message = objectBody?.error?.message
    throw new Error(message || `Analytics service returned HTTP ${response.status}.`)
  }
  if (!body) throw new Error('The analytics service returned an empty response.')
  return body as T
}

function rangeQuery(filters: OverviewFilters): URLSearchParams {
  const query = new URLSearchParams({ start_date: filters.startDate, end_date: filters.endDateExclusive })
  if (filters.stockCode) query.set('stock_code', filters.stockCode)
  return query
}

export function fetchTrend(filters: OverviewFilters, granularity: 'day' | 'month' = 'day', metric: TrendResponse['metric'] = 'net_sales_gbp', fetcher: typeof fetch = fetch): Promise<TrendResponse> {
  const query = rangeQuery(filters); query.set('granularity', granularity); query.set('metric', metric)
  return getJson(`/api/v1/analytics/sales-trend?${query}`, fetcher)
}
export function fetchTopProducts(filters: OverviewFilters, measure: 'units' | 'amount' = 'units', limit = 10, fetcher: typeof fetch = fetch): Promise<ProductsResponse> {
  const query = rangeQuery(filters); query.set('measure', measure); query.set('limit', String(limit))
  return getJson(`/api/v1/analytics/top-products?${query}`, fetcher)
}
export function fetchCountries(filters: OverviewFilters, limit = 100, fetcher: typeof fetch = fetch): Promise<CountriesResponse> {
  const query = rangeQuery(filters); query.set('limit', String(limit))
  return getJson(`/api/v1/analytics/countries?${query}`, fetcher)
}

export function fetchCancellations(filters: OverviewFilters): Promise<CancellationsResponse> {
  return getJson(`/api/v1/analytics/cancellations?${rangeQuery(filters)}`)
}

export async function fetchOverview(
  filters?: OverviewFilters,
  fetcher: typeof fetch = fetch,
): Promise<OverviewResponse> {
  const query = filters ? rangeQuery(filters) : new URLSearchParams()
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

export function formatGbp(amount: string, decimalPlaces = 2): string {
  const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(amount)
  if (!match) return `£${amount}`
  const [, sign, whole, fraction = '00'] = match
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  return `£${sign}${grouped}.${fraction.slice(0, decimalPlaces).padEnd(decimalPlaces, '0')}`
}

export function formatDate(value: string): string {
  const [year, month, day] = value.split('-').map(Number)
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)))
}
