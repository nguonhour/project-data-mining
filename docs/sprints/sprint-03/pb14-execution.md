# PB14 execution evidence — shared filters

**Status: incomplete; not ready for Product Owner acceptance.** This record
captures the repository state inspected on 2026-12-30. It does not assert that
PB14 is implemented or verified.

## Approved scope reviewed

The Sprint 3 readiness record describes PB14 (F23, 5 SP) as shared date and
product filters with consistent loading, empty and error behavior. It calls
for a common filter contract, reset behavior, invalid-input handling and
cross-chart consistency. The acceptance register and backlog still show PB14
as not started.

## Repository state observed

- Current branch: `main`, tracking `origin/main`.
- Working tree already contains uncommitted edits in
  `pipeline/analytics/queries.py`, `web/backend/app/main.py`,
  `web/backend/app/repository.py` and `web/frontend/src/api.ts`.
- The observed edits add optional `stock_code` filtering to analytics query
  contracts and backend routes, and an optional `stockCode` API client filter.
- No product-code filter control or shared filter/reset interaction was found
  in the Vue pages during this evidence pass. Therefore end-to-end filter
  consistency is not established.
- The requested feature branch could not be created: Git reported it could
  not create `.git/refs/heads/feature/pb14-shared-filters.lock` (`Operation notpermitted`). 
  The edits remain on `main` and were not moved or discarded.

## Verification attempted

Commands run from `web/frontend/`:

| Command | Result |
| --- | --- |
| `npm test` | Did not start: installed dependencies lack the Rolldown native binding (`@rolldown/binding-darwin-arm64`; fallback bindings also absent). |
| `npm run build` | Did not start for the same missing native binding. No build or test pass is claimed. |

No browser verification, cross-chart product filter verification, reset/invalid
input checks, or screenshots were produced in this pass. No backend test run
is recorded here.

## Acceptance assessment

PB14 remains **incomplete**. A real UI filter and reset behavior, validation,
consistent propagation across applicable analytics calls, automated checks,
browser verification, production build, screenshots, and an authorized feature
branch are still needed. Keep PB14 at 0 accepted story points until those
checks have actual evidence and the Product Owner accepts it.

## Subsequent reconciliation — 2026-12-30

The following checks were run after the initial evidence entry above. The
earlier failed local frontend run remains recorded as historical evidence; the
Node 24 Docker run below is a later, separate result.

### Git and implementation inspection

- `git branch --show-current` reports `main`. No local or remote branch matching
  `feature/pb14*` exists. The earlier feature-branch creation attempt remains
  blocked by permission to write under `.git`.
- The four pre-existing source edits remain present, and this evidence file is
  the only additional untracked path. No source changes were discarded.
- The shared date inputs and half-open range validation exist in `App.vue`;
  the selected dates are passed to the five page modes (Overview, Sales,
  Product, Country and Cancellation). There is no Reset control.
- Backend route and query edits accept `stock_code` for Overview, Sales,
  Product, Country and Cancellation. The API client has a `stockCode` option
  for trend/product/country/cancellation calls, but `fetchOverview` does not
  send it. `App.vue` and the page components have no product filter input or
  shared product-filter state. Therefore product filtering is not propagated
  through the UI and Overview.
- The current backend source passes an empty list for an omitted product
  filter to trend, product, country and cancellation query contracts. Those
  query contracts interpret an empty array as a real filter matching no rows.
  `overview_data` converts empty lists to `None`, but the other repository
  paths do not. This is the reason the current-source live regression run
  returns empty results for several unfiltered analytics calls.

### Tests and build

| Check | Actual result |
| --- | --- |
| Frontend `npm test` using Node `v25.6.1` on the host | Could not start: Rolldown native binding missing. Preserved as the earlier failed attempt above. |
| Frontend `npm test` using documented `node:24.15.0-alpine3.22` Docker image | **14 passed**, 3 test files passed. |
| Frontend `npm run build` using the same Node 24 Docker image | **Passed**: Vue type check and Vite production build; output `dist/index.html`, CSS and JS bundles. |
| Backend tests against the current working-tree source using the existing API image, local `.env`, and warehouse network | **22 ran; 16 passed and 6 failed**. PB11 tests passed; 4 PB12 test cases and 2 PB13 boundary subcases failed with zero/empty analytics results after the current filter plumbing. |
| Backend tests inside the already-running API container | **22 passed**, but this container serves its previously built image, not the current working-tree source; this is not evidence that the edits pass. |

### Live API and PostgreSQL comparison

The existing local gateway and PostgreSQL were healthy. A read-only query of
the active facts for `2009-12-01 <= event_date < 2009-12-03` and stock code
`85123A` returned **36 eligible sale lines, 1,011 sale units and GBP
2,656.4100 gross sales**.

The already-running gateway returned the same top two products with and
without `stock_code=85123A` (22086 and 84879). The running container therefore
does not demonstrate the current filter implementation; it is a previously
built API image. No current-source product-filter result has been reconciled
to the direct PostgreSQL aggregate.

### Browser and mobile verification

Browser setup failed with `privileged native pipe bridge is not available;
browser-client is not trusted`. No browser interaction or screenshot was
performed. Consequently the requested five pages × three viewports (360, 390
and 430 px), all **15 combinations**, remain unverified. Product/date filter
interaction, reset, invalid input, empty results and mobile behavior have no
browser evidence.

### Current acceptance assessment

PB14 remains **not ready for Product Owner acceptance (0/5 accepted SP)**.
Although the date range code exists and the Node 24 test/build succeed, the
product filter is not present in the UI, there is no reset control, current
working-tree backend tests have six failures, the live gateway is stale, and
browser/mobile verification and screenshots are absent. The branch also
remains `main` because Git metadata is not writable in this workspace. These
are implementation and environment blockers, not merely stale documentation.

## Final implementation run — 2026-12-30

This later run supersedes the earlier `not ready` assessment above. Earlier
failed test/browser attempts remain as historical evidence.

### Git and implementation

- Current branch: `feature/pb14-shared-filters`. The branch already existed
  when checked; switching to it succeeded. All prior uncommitted work was
  preserved.
- Empty product-filter lists are normalized to an unrestricted scope before
  executing date, product, country and cancellation query contracts. A
  non-empty valid code remains parameterized; a valid code with no matches
  returns empty collections/zero metrics; malformed input returns a controlled
  422 `invalid_filter` response. No digit-only rule was introduced.
- The shared filter panel now has inclusive start date, exclusive end date,
  product-code input, Apply and Reset. Validation accepts printable product
  codes up to 64 characters. Reset restores the initial date range and clears
  the product code. Applied filter state is retained across page navigation
  and passed to Overview, Sales, Product, Country and Cancellation requests.
- `fetchOverview` now sends `stock_code`; each other analytics client receives
  the same applied product and date range.

### Current-source verification

| Check | Result |
| --- | --- |
| Backend suite in rebuilt API image, current source | **25 passed**, 0 failed. Includes PB11–PB13 regressions and 3 PB14 tests for all-endpoint product reconciliation, invalid filters and valid no-match results. |
| Frontend suite in `node:24.15.0-alpine3.22` | **18 passed**, 3 files passed. Includes all-five-endpoint filter propagation, Apply/Reset, validation and product empty-state assertions. |
| Production build in `node:24.15.0-alpine3.22` | **Passed** (`vue-tsc -b` and Vite 8.4.6 production build). |
| Runtime rebuild | Rebuilt/restarted only the `api` and `gateway` services from the working tree. API readiness returned HTTP 200. PostgreSQL services and volumes were not rebuilt or modified. |

### Live warehouse reconciliation

All requests used `[2009-12-01, 2009-12-03)` and the rebuilt local API.
Read-only direct PostgreSQL queries and current-source integration tests
confirmed these `85123A` results:

| Endpoint/measure | Actual result |
| --- | --- |
| Overview eligible lines | 38 total clear lines: 36 sales, 1 cancellation and 1 zero-value adjustment |
| Overview gross sales | GBP 2,656.4100 |
| Overview cancellation magnitude / net sales | GBP 2.9500 / GBP 2,653.4600 |
| Product sales units | 1,011 |
| Sales trend net | Dec 1 GBP 699.4700; Dec 2 GBP 1,953.9900; sum GBP 2,653.4600 |
| Product ranking | Only `85123A`, 1,011 units, GBP 2,656.4100 gross |
| Country net | UK GBP 1,411.7600 (36 lines), Netherlands GBP 1,224.0000 (1), Germany GBP 17.7000 (1); sum GBP 2,653.4600 |
| Cancellation analytics | 1 cancellation invoice / 37 eligible invoice IDs; signed GBP -2.9500, magnitude GBP 2.9500, share 2.7027% |

The valid no-match code `NO-MATCH-PB14` returned zero overview lines, empty
product and country collections, zero eligible cancellation invoices and a
null cancellation share. Unfiltered live overview values remain 6,500 lines,
234 qualifying orders, 182 identified customers, gross GBP 117,866.0100,
cancellation magnitude GBP 1,929.3900 and net GBP 115,936.6200. Unfiltered
cancellation analytics remain 52 of 286 invoice IDs, signed GBP -1,929.3900,
magnitude GBP 1,929.3900 and share 18.1818%.

### Browser limitation and manual verification

Chrome verification remains blocked because browser setup reports
`privileged native pipe bridge is not available; browser-client is not
trusted`. No browser screenshots or viewport pass are claimed. The full set of
five pages at 360, 390 and 430 px (15 combinations) remains unverified.

Reproducible manual check when Chrome is available:

1. Open `http://localhost:8088/`. Set From `2009-12-01`, To `2009-12-03`, and
   Product code `85123A`; click **Apply filters**.
2. Check Overview totals: 38 eligible lines, gross £2,656.41, cancellations
   £2.95 and net £2,653.46.
3. Visit Sales, Product, Country and Cancellation. Confirm their calls retain
   the same date bounds and product code; Product should show `85123A`, 1,011
   units and £2,656.41 gross.
4. Click **Reset filters** and confirm the product field is blank and the
   default date range is restored. Enter a 65-character code and apply; the
   inline validation alert should appear without a request.
5. Apply `NO-MATCH-PB14`; verify zero/empty states. Repeat at 360, 390 and
   430 px for Overview, Sales, Product, Country and Cancellation, checking
   that controls, charts and tables do not overlap.

### Final acceptance readiness

PB14 is **implementation-ready for Product Owner review, subject to browser
verification**. Backend, frontend unit/integration tests, production build,
runtime rebuild and direct database reconciliation passed. Desktop/mobile
Chrome verification and screenshots are the remaining acceptance limitation;
do not mark browser acceptance complete until those checks are performed.

## Successful Chrome verification — 2026-12-30

The project-owned `npm run verify:browser` script was updated for the PB14
Apply/Reset labels and product filter. Its first attempts exposed stale
selectors, an input `maxlength` that prevented the long-input validation path,
and a page-request race where an older product response could replace a newer
empty result. The maxlength and latest-response behavior were corrected; the
script was rerun against the rebuilt working-tree application and completed
successfully. Those failed runs remain recorded in command history but are
superseded by this successful result.

- Chrome verification result: **passed**. Normal-operation browser errors: 0;
  all mobile viewport runs reported no console/page errors.
- Desktop filter path passed: half-open date filtering, `85123A` Apply,
  Overview/Sales/Product/Country/Cancellation consistency, Reset to default
  dates with no product, 65-character product validation, equal-date
  validation, and valid no-match empty results.
- Browser-visible `85123A` values matched the read-only PostgreSQL and rebuilt
  API evidence above: 38 clear lines, gross GBP 2,656.4100, net GBP 2,653.4600,
  1,011 product units, and cancellation magnitude GBP 2.9500.
- All **15** page/viewport combinations passed at widths 360, 390 and 430 px.
  Each reported `document == main == viewport`, a hidden closed drawer, zero
  drawer animations, and unobstructed visible headings, date/product inputs,
  Apply/Reset controls, charts and tables where present.

Actual screenshots captured by the Chrome script (full-page PNGs):

- Desktop filtered overview: [pb14-product-filter-desktop.png](evidence/pb14-product-filter-desktop.png)
- 360 px: [Overview](evidence/pb14-overview-360.png), [Sales](evidence/pb14-sales-trend-360.png), [Product](evidence/pb14-products-360.png), [Country](evidence/pb14-countries-360.png), [Cancellation](evidence/pb14-cancellations-360.png)
- 390 px: [Overview](evidence/pb14-overview-390.png), [Sales](evidence/pb14-sales-trend-390.png), [Product](evidence/pb14-products-390.png), [Country](evidence/pb14-countries-390.png), [Cancellation](evidence/pb14-cancellations-390.png)
- 430 px: [Overview](evidence/pb14-overview-430.png), [Sales](evidence/pb14-sales-trend-430.png), [Product](evidence/pb14-products-430.png), [Country](evidence/pb14-countries-430.png), [Cancellation](evidence/pb14-cancellations-430.png)

The earlier manual-verification fallback is no longer needed for these checks.
PB14 is now **ready for final Product Owner review**. This evidence does not
record Product Owner acceptance.

## Overview chart filter consistency correction — 2026-12-30

The later Product Owner screenshot revealed a real mismatch, not merely a
stale capture. Before the correction, the filtered Overview KPI cards showed
85123A totals, but the chart response and D3 titles still showed the
warehouse-wide daily series: Dec 1 gross GBP 54,513.5000/net GBP 53,173.0300;
Dec 2 gross GBP 63,352.5100/net GBP 62,763.5900. The correction makes the
Overview daily amounts use the same date, product and country filters as its
KPI query. Warehouse ingestion row counts and committed-window coverage remain
warehouse-wide and are now labeled as such in the UI.

Read-only PostgreSQL reconciliation for 85123A (Dec 1 inclusive to Dec 3
exclusive) returned:

| Event date | Eligible sale lines | Gross sales GBP | Net sales GBP |
| --- | ---: | ---: | ---: |
| 2009-12-01 | 20 | 702.4200 | 699.4700 |
| 2009-12-02 | 18 | 1,953.9900 | 1,953.9900 |
| **Sum** | **38** | **2,656.4100** | **2,653.4600** |

These exact sums match the filtered Overview KPI response. The rebuilt Chrome
run inspected the live API-rendered D3 SVG title values and observed gross
`702.4200`, `1953.9900` and net `699.4700`, `1953.9900`. After Reset, the same
browser observed the unfiltered D3 series gross `54513.5000`, `63352.5100`
and net `53173.0300`, `62763.5900`, matching unfiltered KPI totals GBP
117,866.0100 gross and GBP 115,936.6200 net. Filtered and reset chart states
were captured only after the corresponding cards and chart values had settled.

Verification after rebuilding the current working-tree API and Nginx images:

- Backend: **26/26** unittest cases passed, including the new direct-fact to
  chart/KPI reconciliation test and no-match product-filter behavior.
- Frontend: **19/19** Vitest cases passed, including D3 chart title and Reset
  regression coverage.
- Production build: `vue-tsc -b && vite build` passed (Vite 8.4.6).
- Chrome browser script: passed; no normal-operation page or console errors.
- Responsive check: all **15** page/viewport combinations passed (five pages
  at 360, 390 and 430 px). The final screenshots are the listed PB14 captures.
- No warehouse rows or checkpoints were changed; only the API and gateway
  services were rebuilt, leaving the existing PostgreSQL data volume intact.

The earlier contradictory statement that chart filtering was correct is
superseded by this measured finding and fix. This targeted correction is
**ready for final Product Owner review**; it does not itself record acceptance.

## Product Owner acceptance — 2026-12-30

The Product Owner formally accepted PB14 (F23) for **5 SP** after reviewing
the shared filters, Reset behavior, invalid-input and empty-result handling,
cross-page filter propagation, corrected Overview chart, PostgreSQL
reconciliation, current-source test/build results and browser evidence above.
The Product Owner's acceptance is recorded in the Sprint 3
[acceptance register](acceptance-criteria.md). Sprint 3 is **26/26 SP
accepted** and overall core project acceptance is **80/93 SP**. This is
implementation acceptance; administrative closure remains subject to actual
ceremony records.
