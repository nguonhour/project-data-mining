# PB12 — Analytics pages execution evidence

The Product Owner formally accepted PB12 for **8 story points** on
2026-12-30. The approved scope is DOC-03 F19–F21. Live verification covers the
two published development warehouse dates.

## Approved scope and implementation

- **F19:** Daily and monthly gross or net sales trend, chronological periods,
  GBP labels and explicit processed, empty, partial, not-processed and
  out-of-source states.
- **F20:** Bounded product ranking by sale units or gross sales. Products are
  DQ11-clear; stable order is selected metric descending, stock code ascending,
  then description ascending. The response includes rank, product code,
  description, units and four-place GBP amount.
- **F21:** Net sales grouped by the recorded customer-country dimension,
  including the warehouse's `Unknown` label when source rows use that member.
  It is not a store or customer geolocation claim.
- Shared inclusive-start / exclusive-end date controls, responsive sidebar,
  D3 visualizations, tabular values, and loading, empty, failure and unprocessed
  states. Decimal money remains a PostgreSQL numeric serialized as a four-place
  string and is not summed in browser floating point.

New read endpoints:

| Endpoint | Inputs | Output and rule |
| --- | --- | --- |
| `GET /api/v1/analytics/sales-trend` | `start_date`, exclusive `end_date`, `granularity=day\|month`, `metric=gross_sales_gbp\|net_sales_gbp` | Ordered period points with status, exact `amount_gbp` or `null`, processed and unprocessed date counts. |
| `GET /api/v1/analytics/top-products` | `start_date`, exclusive `end_date`, `measure=units\|amount`, `limit=1..50` | DQ11-clear sale lines, deterministic ranking, both sale units and gross GBP. |
| `GET /api/v1/analytics/countries` | `start_date`, exclusive `end_date`, `limit=1..100` | DQ11-clear net sales by customer-country dimension and eligible line count. |

The contracts reuse `pipeline/analytics/queries.py` and read only active
committed warehouse views. No SQL migration, warehouse data or checkpoint was
modified. The December 1–2 slice has no committed unknown-country transaction;
the API therefore does not invent a zero-valued `Unknown` row. A DOC-09-style
country fixture verifies `United Kingdom GBP 15.0000` and `Unknown GBP
30.0000`, with an unresolved DQ11 line excluded from the latter.

## Actual warehouse results

The selected live range was `[2009-12-01, 2009-12-04)`:

- Daily net sales: Dec 1 **GBP 53,173.0300**, Dec 2 **GBP 62,763.5900**.
- Dec 3: `not_processed`, amount `null`; it is not shown as zero sales.
- Monthly Dec 2009: **GBP 115,936.6200** for the two processed dates, status
  `partially_processed`, 2 processed dates and 1 unprocessed date.
- Top five products by sale units are directly reconciled to a separate query
  of `retail_dw.v_active_transactions`. Browser top three: `22086` / 1,592,
  `84879` / 1,393, `85123A` / 1,011.
- Customer-country results reconcile to a direct warehouse aggregation.
  United Kingdom: 6,170 eligible lines and **GBP 102,564.1300** net; Netherlands:
  23 and **GBP 5,711.0400**; Portugal: 79 and **GBP 2,454.6800**.
- Unit and amount measures, ordering and exact numeric values are returned from
  parameterized PostgreSQL queries. Product and country result sizes are
  bounded.

## Verification evidence

- Backend: `docker compose -f infra/backend/compose.yaml exec -T api python -m unittest discover -s tests -v` — **18 tests passed**, including 12 existing PB11 regression checks and 6 PB12 checks for day/month trends, direct warehouse reconciliation, product ordering/repeatability, country totals, unknown-country fixture, and request bounds.
- Frontend: `docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm test` — **10 tests passed** across 2 files. Added same-origin request/half-open filter checks for all three new endpoint clients.
- Production: `npm run build` in `node:24.15.0-alpine3.22` succeeded (Vue typecheck and Vite build).
- Browser: `npm run verify:browser` opened the live Nginx app at `http://127.0.0.1:8088/`, queried the existing PostgreSQL-backed API, verified date filtering, country/product/trend rendering, unprocessed status and an injected API error. Normal-operation browser/page errors: **0**. At 390×844 the country page document width was 390 px; at 1440×1000 desktop, all PB12 pages rendered.
- Existing PB11 distinct customer check remained 91 + 94 per day versus 182 combined for Dec 1–2.

Screenshots (captured from the actual browser session):

- [Sales trends — desktop](evidence/pb12-sales-trend-desktop.png)
- [Product analytics — desktop](evidence/pb12-products-desktop.png)
- [Country analytics — desktop](evidence/pb12-countries-desktop.png)
- [Country analytics — mobile](evidence/pb12-countries-mobile.png)
- Existing PB11 [overview desktop](evidence/pb11-dashboard-desktop.png) and
  [overview mobile](evidence/pb11-dashboard-mobile.png) were preserved.

## Limits and acceptance

Only the currently committed Dec 1–2 windows were used for live verification;
full-history query performance is unmeasured. No PB13 cancellation page or
PB14 feature set was implemented. Unknown country is validated with an
aggregate fixture because the bounded live dates contain no such row. No API
p95 claim is made.

## Final mobile layout review — 2026-12-30

The Product Owner accepted the reported backend, data correctness and desktop
visualization evidence and requested a mobile correction before final PB12
acceptance.

At 390 px, Chrome reproduced the old fixed drawer overlapping the page after
a navigation click. Its right edge measured 246 px at the first animation
frame after the click and 0 px when the 200 ms transform finished. The old
CSS still applied the drawer's shadow in the closed state. The earlier
screenshot waited for page content and checked document width, which could
both pass while the drawer was sliding out.

The closed mobile drawer now uses `display: none` and closes immediately.
The open drawer has a dimmed backdrop and a close button. Backdrop taps,
Escape and navigation selection also dismiss it. Opening moves focus to the
close button, Tab stays within the drawer, and dismissal returns focus to
the hamburger. The main content is inert while the drawer is open. The
desktop retains its fixed sidebar.

Chrome exercised Overview, Sales, Product and Country at **360, 390 and
430 CSS pixels** against the local Nginx and PostgreSQL backed API. All
12 page and width combinations passed. In each case, the main content and
document matched the viewport width, and the closed drawer computed to
`display: none` with zero running animations. Browser hit tests checked
headings, both date inputs, the Apply dates button, chart selectors, SVG
charts and tables where present. The test also exercised drawer dismissal,
keyboard focus and mobile navigation, with zero mobile console or page
errors. The desktop browser regression checks passed.

For December 1 inclusive to December 4 exclusive, all four pages identify
the range as partially processed. The monthly sales view shows **GBP
115,936.62** and **2 of 3 selected dates processed**. Japan's country net
sales display as **£-208.75**, matching the live API's **-208.7500 GBP**.
The accepted analytical calculations are preserved.

New screenshots were captured after the drawer was hidden and page content
was verified. The 390 px country screenshot replaces the previous mobile
capture.

| Page | Browser evidence |
| --- | --- |
| Overview | [390 px](evidence/pb12-overview-mobile-390.png) |
| Sales | [390 px, monthly partial total](evidence/pb12-sales-trend-mobile-390.png) |
| Product | [390 px](evidence/pb12-products-mobile-390.png) |
| Country | [360 px](evidence/pb12-countries-mobile-360.png), [390 px](evidence/pb12-countries-mobile.png), [430 px](evidence/pb12-countries-mobile-430.png) |

The final frontend run passed all **10 Vitest tests** and the Vue typecheck and
Vite production build in Node 24.15.0. The live Chrome run passed via
`npm run verify:browser`. These are mobile viewport checks in desktop
Chrome.

## Formal acceptance — 2026-12-30

The Product Owner accepted the bounded warehouse reconciliation, 18 passing
backend tests, 10 passing frontend tests, production build, desktop Chrome
verification and corrected mobile drawer. All 12 mobile page and width
checks passed. Sprint 3 accepted progress is **18/26 SP** and overall core
project acceptance is **72/93 SP**.
