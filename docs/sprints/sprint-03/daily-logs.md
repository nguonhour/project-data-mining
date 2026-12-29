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
