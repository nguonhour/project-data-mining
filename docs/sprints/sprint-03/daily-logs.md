# Sprint 3 daily logs

## 2026-12-29 — PB10 analytical SQL

- Confirmed clean `main` at PB09 merge `f3a5176`; created
  `feature/pb10-analytical-sql`.
- Reviewed DOC-03, DOC-05, DOC-06, DOC-07, DOC-09 and the Sprint 3 readiness
  checklist. PB10 is F14 grouping/filter/drill-down and F15 dashboard summaries
  (5 SP). Did not begin PB11–PB14.
- Reused the existing PB08 warehouse, active snapshot and migrations. Added
  parameterized DB-API contracts, deterministic fixture tests and read-only
  integration checks. No warehouse rows, schema, checkpoint, or Airflow
  configuration were changed.
- Six unit tests passed; eight read-only PostgreSQL integration tests passed.
  [PB10 execution evidence](pb10-execution.md)
- PB10 is ready for Product Owner review; no Sprint 3 story points are recorded
  as accepted yet.

## PB10 formal acceptance — 2026-12-29

- The Product Owner accepted PB10 for 5 story points based on its verified
  analytical query contracts, DOC-09 fixtures, direct fact reconciliation and
  14 passing automated tests. [Acceptance record](acceptance-criteria.md)
- Sprint 3 accepted progress is 5 of 26 SP. Overall core project acceptance is
  59 of 93 SP. PB11–PB14 remain unstarted.
- Preserved the measured 15.605 ms warm-cache query execution as a single
  database observation; it is not an API p95 benchmark. No additional query
  benchmark or historical batch was run for acceptance.

## PB11 backend implementation — 2026-12-29

- Verified clean `main` after PB10 merge and created
  `feature/pb11-backend-api`. Reviewed DOC-03, DOC-05, DOC-06, DOC-07 and
  DOC-09 plus Sprint 3 readiness.
- Implemented a read-only FastAPI overview API using the accepted PB10 query
  contracts, isolated API credentials, private Docker networking and a
  loopback-only Nginx gateway. No warehouse schema or data was changed.
- Verified 12 automated tests; a live request reconciled 6,500 committed lines,
  GBP 117,866.0100 gross, GBP 1,929.3900 cancellations, GBP 115,936.6200 net,
  234 qualifying orders and 182 identified customers against the two published
  warehouse dates. API timing was measured separately from SQL timing.
- PB11 backend is ready for review, but DOC-07 also requires Vue/D3 overview
  cards. The backend-only increment is documented in [PB11 execution
  evidence](pb11-execution.md); the full PB11 completion follows below.

## PB11 Vue/D3 overview dashboard — 2026-12-29

- Completed the DOC-07 overview cards and dashboard using Vue 3, TypeScript,
  Vite and D3. Nginx now serves the built SPA at `http://localhost:8088/` and
  continues to proxy the same-origin API, health and Swagger routes.
- Eight frontend automated tests passed. The production typecheck/build
  succeeded. Live Chrome checks verified actual warehouse cards, inclusive /
  exclusive date filtering, error display, unprocessed status, mobile layout
  and zero console errors during normal operation.
- Verified distinct customers: December 1 = 91, December 2 = 94, combined
  December 1–2 = 182 (daily sum = 185). The API's combined count is used as-is.
- Captured [desktop](evidence/pb11-dashboard-desktop.png) and
  [mobile](evidence/pb11-dashboard-mobile.png) screenshots. Full PB11 is
  implementation-ready for final Product Owner acceptance at that checkpoint.

## PB11 formal acceptance — 2026-12-29

- The Product Owner accepted PB11 for 5 SP based on the verified FastAPI
  backend, Vue/D3 dashboard, live PostgreSQL integration, browser verification,
  20 passing automated tests and successful production build.
- Verified the dashboard count label against PB10 `eligible_lines`, which is
  the count of scoped rows with `dq11_review_status = 'clear'`. The card now
  reads “DQ11-clear transaction lines.”
- Sprint 3 accepted progress is **10/26 SP** and overall core project
  acceptance is **64/93 SP**. Preserved both browser screenshots and all
  measured evidence in [PB11 execution evidence](pb11-execution.md).

## PB12 analytics pages implementation — 2026-12-29

- Continued from verified clean `main` after PB11 merge on dedicated branch
  `feature/pb12-analytics-pages`. Reviewed DOC-03 F19–F21, DOC-06 endpoint
  contracts, DOC-07 PB12 scope and DOC-09 TC19–TC21 before implementation.
- Added parameterized read-only trend, product-ranking and customer-country
  endpoints backed by PB10 query contracts, plus Vue/D3 pages under the
  existing sidebar and shared date controls. No warehouse writes, migration,
  historical replay or PB13/PB14 implementation occurred.
- Verified daily values GBP 53,173.0300 and GBP 62,763.5900 and Dec 3 as
  unprocessed/null; monthly Dec 2009 is GBP 115,936.6200 for two processed and
  one unprocessed day. Product and country API values matched direct warehouse
  aggregations. The Dec 1–2 slice has no `Unknown` country facts; an aggregate
  DOC-09 fixture verified the Unknown label and GBP 30.0000 while excluding an
  unresolved DQ11 fixture row.
- Backend regression/integration suite: 18 passed. Frontend suite: 10 passed.
  Vue typecheck/Vite production build succeeded. Chrome verification at 1440 ×
  1000 and 390 × 844 showed live results, shared date filtering, API error and
  unprocessed states, zero normal-operation console errors, and no mobile
  horizontal overflow. PB12 screenshots are linked from [execution
  evidence](pb12-execution.md).
- PB12 implementation is ready for Product Owner review but is not yet
  accepted. Sprint 3 accepted progress remains **10/26 SP**; overall core
  acceptance remains **64/93 SP**. Full-history query performance is unverified.

## PB12 formal acceptance — 2026-12-30

- The Product Owner accepted F19–F21 for 8 SP. The decision covers warehouse
  reconciliation, 18 passing backend tests, 10 passing frontend tests, the
  production build and desktop Chrome verification.
- The mobile drawer now hides completely when closed. Chrome verified
  dismissal and focus behavior and all 12 page and width combinations
  across Overview, Sales, Product and Country at 360, 390 and 430 CSS pixels.
  Signed country totals, partial-period labels and the settled screenshots
  are recorded in [PB12 execution evidence](pb12-execution.md).
- Sprint 3 accepted progress is **18/26 SP** and overall core project
  acceptance is **72/93 SP**. PB13 and PB14 remain pending.

## PB13 cancellation analytics implementation — 2026-12-30

- Implemented F22 on `feature/pb13-cancellation-analytics` from the PB12
  merge. The API and Vue/D3 page use shared dates and approved DQ11 rules.
- TC22 returned 1 of 3 invoices and GBP 10.0000 in magnitude. The two
  published dates reconciled at 52 of 286 invoices, GBP 1,929.3900 in
  magnitude and 18.1818% share.
- All 22 backend and 14 frontend tests passed. The production build and
  desktop and mobile Chrome checks passed, including 15 mobile page and
  width checks. [Execution evidence and screenshots](pb13-execution.md)
- PB13 is ready for Product Owner review. Accepted progress is **18/26 SP**
  for Sprint 3 and **72/93 SP** overall.

## PB13 formal acceptance — 2026-12-30

- Product Owner accepted PB13 for 3 SP. Cancellation invoice count, signed
  amount, magnitude and invoice share were reconciled to PostgreSQL; the
  accepted implementation evidence records its actual test and browser checks.
- Sprint 3 accepted progress was **21/26 SP** and overall core acceptance was
  **75/93 SP**. PB14 remained the final Sprint 3 implementation item.

## PB14 shared filters and final chart correction — 2026-12-30

- Product Owner accepted PB14 F23 for 5 SP after shared product/date filters,
  Reset, invalid-input and empty-result handling, and propagation across all
  five pages were verified. Direct PostgreSQL reconciliation confirmed 85123A
  daily gross GBP 702.4200 and GBP 1,953.9900, net GBP 699.4700 and GBP
  1,953.9900; sums match the overview KPI totals.
- A screenshot review identified that the overview chart still used
  unfiltered daily amounts. The API response was corrected and a D3/KPI
  regression test was added. The browser verified filtered chart values and
  Reset restoration against the actual running app.
- Current-source verification: 26 backend tests and 19 frontend tests passed;
  production build passed; Chrome checked all 15 page/viewport combinations
  at 360, 390 and 430 px with zero normal-operation browser errors. Actual
  screenshots and limitations are in [PB14 evidence](pb14-execution.md).
- Sprint 3 implementation acceptance is **26/26 SP**; overall core acceptance
  is **80/93 SP**. Administrative ceremony outcomes are not asserted.
- Sprint 4 entry is prepared for PB15 (8 SP) and PB16 (5 SP), totaling 13
  core SP. Full-history replay, system-scale performance and API p95 remain
  unverified. Optional ML stays outside core scope.
