import type { OverviewResponse } from '../src/api'

export const overviewFixture: OverviewResponse = {
  source: {
    data_start_date: '2009-12-01',
    data_end_date_exclusive: '2011-12-10',
    latest_committed_event_date: '2009-12-02',
    latest_committed_window_start: '2009-12-02',
    committed_window_count: 2,
  },
  filters: { start_date: null, end_date_exclusive: null, stock_codes: [], country_names: [] },
  metrics: {
    eligible_transaction_lines: 6500,
    signed_amount_gbp: '115936.6200',
    gross_sales_gbp: '117866.0100',
    cancellation_amount_gbp: '1929.3900',
    net_sales_gbp: '115936.6200',
    qualifying_orders: 234,
    identified_customers: 182,
    unknown_customer_sale_lines: 1870,
    cancellation_invoices: 52,
    dq11_review_lines: 0,
    dq11_unknown_lines: 0,
  },
  date_processing: [
    { event_date: '2009-12-01', status: 'processed', input_rows: 3223, accepted_rows: 3223, quarantined_rows: 0, gross_sales_gbp: '54513.5000', cancellation_amount_gbp: '1340.4700', net_sales_gbp: '53173.0300' },
    { event_date: '2009-12-02', status: 'processed', input_rows: 3277, accepted_rows: 3277, quarantined_rows: 0, gross_sales_gbp: '63352.5100', cancellation_amount_gbp: '588.9200', net_sales_gbp: '62763.5900' },
    { event_date: '2009-12-03', status: 'not_processed', input_rows: 0, accepted_rows: 0, quarantined_rows: 0, gross_sales_gbp: null, cancellation_amount_gbp: null, net_sales_gbp: null },
  ],
}

export function apiResponse(value: OverviewResponse, ok = true, status = 200) {
  return { ok, status, json: async () => value } as Response
}
