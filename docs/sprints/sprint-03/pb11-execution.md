# PB11 — FastAPI overview backend execution evidence

## Scope and review

PB11 is a 5 SP item in DOC-07. Its approved wording is “FastAPI overview
route and Vue/D3 overview cards” (F16–F18). The backend and responsive
overview dashboard described here are implemented and verified; PB11 has not
yet been formally accepted and contributes 0 SP. No PB12, PB13, or PB14 work
was started.

The implementation started from clean `main` after PB10 was merged and created
`feature/pb11-backend-api`. DOC-03, DOC-05, DOC-06, DOC-07 and DOC-09 and the
Sprint 3 readiness record were reviewed. The route reuses
`pipeline/analytics/queries.py`. No warehouse schema, facts, checkpoint,
migrations, or historical batches were changed.

The reviewed F16–F18 scope is the sales overview with gross/net GBP amounts,
distinct qualifying invoice/order count and distinct known-customer count.
Unknown customers are not counted as identified and their presence is
disclosed. DOC-09 overview fixture expectations remain covered by PB10 query
tests; PB11 adds API-client/UI checks and live aggregate reconciliation.

## Runtime and deployment

| Component | Verified runtime |
| --- | --- |
| API image | Linux ARM64 |
| Python | 3.12.12 |
| FastAPI | 0.170.0 |
| Uvicorn | 0.58.0 |
| Psycopg / pool | 3.3.4 / 3.3.4 |
| Pydantic / Starlette | 2.14.4 / 1.11.2 |
| HTTPX2 test client dependency | 2.18.4 |
| Nginx gateway | 1.30.9 |
| Existing warehouse | PostgreSQL 18.7, ARM64 container |

Compose joins the existing private warehouse network. Only Nginx is published
to host loopback at `127.0.0.1:8088`; PostgreSQL has no host port mapping. The
API uses a dedicated `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`
login with default read-only transactions and SELECT grants only on required
analytics/control relations. A local generated credential is in the ignored
`infra/backend/.env`; it is not included in this evidence.

Setup, routes, parameters and stop commands are in
[`infra/backend/README.md`](../../../infra/backend/README.md). Swagger UI is at
`http://localhost:8088/docs`; OpenAPI JSON is at
`http://localhost:8088/openapi.json`.

## API contract

| Endpoint | Behavior |
| --- | --- |
| `GET /api/v1/health/live` | Process liveness; does not require database access. |
| `GET /api/v1/health/ready` | Readiness query to active analytics relation. |
| `GET /api/v1/analytics/overview` | Overview metrics using PB10 contracts and active committed data. |

Overview accepts optional `start_date` (inclusive) and `end_date` (exclusive),
which must be supplied together, and repeatable exact-match `stock_code` and
`country` filters. Invalid input returns 422 with a stable JSON error shape;
database/source unavailability returns sanitized 503; a valid empty scope
returns 200 and zero metrics. Dates with no committed batch are labeled
`not_processed`, distinct from committed empty dates. Monetary values serialize
as exact four-place GBP decimal strings. Customer identifiers and keys are not
returned. Counts of unknown-customer sales and DQ11 review states are disclosed;
the PB10 merchandise eligibility rule is retained.

## Actual warehouse verification

A live request through Nginx used `start_date=2009-12-01` and exclusive
`end_date=2009-12-04`. It read the two already-published dates only; no data
was replayed. The API response was:

```json
{
  "metrics": {
    "eligible_transaction_lines": 6500,
    "signed_amount_gbp": "115936.6200",
    "gross_sales_gbp": "117866.0100",
    "cancellation_amount_gbp": "1929.3900",
    "net_sales_gbp": "115936.6200",
    "qualifying_orders": 234,
    "identified_customers": 182,
    "unknown_customer_sale_lines": 1870,
    "cancellation_invoices": 52,
    "dq11_review_lines": 0,
    "dq11_unknown_lines": 0
  },
  "date_processing": [
    {"event_date":"2009-12-01","status":"processed","input_rows":3223,"accepted_rows":3223,"quarantined_rows":0,"net_sales_gbp":"53173.0300"},
    {"event_date":"2009-12-02","status":"processed","input_rows":3277,"accepted_rows":3277,"quarantined_rows":0,"net_sales_gbp":"62763.5900"},
    {"event_date":"2009-12-03","status":"not_processed","input_rows":0,"accepted_rows":0,"quarantined_rows":0,"net_sales_gbp":null}
  ]
}
```

The live response reconciled to 6,500 committed DQ11-clear transaction lines and the
accepted PB10 sums for the two published days. A separate direct query of
`v_active_transactions` verified the 1,870 unknown-customer sale-line count.
The API reported source period `[2009-12-01, 2011-12-10)`, latest committed
event date and window start `2009-12-02`, and two committed windows. The third
date was explicitly unprocessed, not treated as an empty processed day.

## Automated checks and response timing

The actual in-container command
`python -m unittest discover -s /app/tests -v` passed **12 tests**. Coverage
includes live facts and PB10 reconciliation, inclusive/exclusive date
boundaries, empty/unprocessed status, product and country filters, validation
errors, injection-shaped filter values, decimal string precision, no customer
identifier exposure, OpenAPI/schema, liveness/readiness, sanitized connection
failure, and enforcement of the API role's read-only privileges.

Twenty sequential warm HTTP GETs through the loopback Nginx gateway returned
200. Observed wall times: minimum **36.739 ms**, arithmetic mean **40.515 ms**,
maximum **60.256 ms**. This small sample is descriptive only; no percentile or
SLO is claimed. It is separate from PB10's 15.605 ms warm-cache SQL observation,
which is not an API p95 measurement.

## Security and integration status

The filter values are passed through PB10 parameterized query contracts, not
interpolated into SQL. An injection-shaped product value returned an empty
result without changing query structure. API error bodies omit SQL, credentials
and driver exception details. The read-only role test confirmed no fact INSERT
or control UPDATE privilege. The gateway binds to loopback and no PostgreSQL
host port is exposed. The ignored credential file was checked separately from
tracked source/evidence.

The Vue client calls the documented overview route and consumes the response
fields above. It formats exact GBP strings for display without converting them
to binary floats. Date status distinguishes processed-empty from unprocessed
windows.

## Vue/D3 overview dashboard

DOC-03 F16–F18, DOC-06 and the DOC-07 PB11 wording were completed with a
single overview page in `web/frontend/`. It has a navy/teal sidebar, responsive
header, inclusive-start/exclusive-end date controls, six KPI cards (gross,
net, cancellations, distinct qualifying invoices, distinct identified
customers, and DQ11-clear transaction lines), a D3 grouped daily gross/net bar
chart, and source coverage / per-date processing status. Later-scope navigation
items are visibly labeled as planned and do not link to unimplemented pages.

The UI calls only the same-origin `/api/v1/analytics/overview` API. It uses the
API's range-level distinct customer count directly; it does not add daily
customer counts. Decimal GBP values stay strings through API transport and are
formatted for display without calculating business totals in the browser.
Chart values are converted only for visual scale coordinates. Unprocessed
dates are called out and receive no zero-sales bars; processed-empty windows
have a separate label. Loading, failed request, empty chart, and date-filter
error states are implemented.

Verified package pins: Node 24.15.0, Vue 3.5.48, TypeScript 5.9.3, Vite
8.4.6, D3 7.9.2, Vitest 5.1.2, jsdom 31.3.0, and Playwright Core 1.66.1.
Dashboard tests use Vue's runtime with DOM APIs; no component test helper is
required. Production Vite output was **46 transformed modules**, 119.01 kB JavaScript
(44.49 kB gzip), and 13.12 kB CSS (3.84 kB gzip). The production build runs
`vue-tsc -b` before `vite build`.

The actual Chrome run through Nginx confirmed HTTP 200 for the app, real
warehouse cards, date-filtered December 2 results (3,277 lines and
GBP 62,763.5900), API error messaging, and mobile layout at 390 × 844 with
document width equal to viewport width (390 px). Browser console/page errors
during normal operation: **0**. The test deliberately supplied a 503 response
to check the error state; Chrome reports the expected failed-resource notice
for that injected request only.

Distinct-customer reconciliation from live API requests: December 1 = 91,
December 2 = 94, and combined December 1–2 = 182. The combined count is lower
than 91 + 94 = 185 because customers present on both days are counted once.

Automated frontend tests: **8 passed** across API client and dashboard tests.
The existing backend suite was rerun after frontend integration: **12 passed**.
The locked dependency audit reported **0 vulnerabilities**.
The live browser run generated [desktop screenshot](evidence/pb11-dashboard-desktop.png)
and [mobile screenshot](evidence/pb11-dashboard-mobile.png).

Desktop capture (1440 × 1062):

![RetailInsight overview dashboard on desktop](evidence/pb11-dashboard-desktop.png)

Mobile capture (390 × 1918; 390 px viewport with no horizontal overflow):

![RetailInsight overview dashboard on mobile](evidence/pb11-dashboard-mobile.png)

Nginx serves the built frontend at `/`, while `/api/`, `/docs`, `/openapi.json`
and health routes remain available through the same loopback-only gateway.
The gateway image copies the built `web/frontend/dist/`; follow
[`infra/backend/README.md`](../../../infra/backend/README.md) to run `npm ci`,
tests, the production build, and Compose in sequence. PostgreSQL remains
unexposed. A diagnostic output exposed the prior generated API password during
setup; it was rotated immediately and the running API was restarted. The new
password remains only in the ignored mode-0600 `.env` file; the old value is
invalid.

## PB10 line-count contract verification

PB10 `summary()` defines `eligible_lines` as
`COUNT(*) FILTER (WHERE dq11_review_status = 'clear')` over its scoped active,
committed transaction rows. The dashboard card is labeled **DQ11-clear
transaction lines**, and its note states “Committed rows with DQ11 status
clear.” This avoids implying that the count is only sales or only positive
transactions. DQ11-unresolved and DQ11-unknown rows are excluded from this
count, consistent with the PB10 query contract and DQ11 KPI eligibility.

## Acceptance state

The Product Owner formally accepted PB11 for **5 SP** based on the verified
FastAPI backend, Vue/D3 dashboard, live PostgreSQL integration, browser
verification, 20 passing automated tests, and successful production build.
Sprint 3 accepted progress is **10/26 SP** and overall core project
acceptance is **64/93 SP**. No PB12–PB14 work, forecasting, additional
warehouse publication or schema change was performed.
