# PB13 cancellation analytics

PB13 implements DOC-03 F22 for 3 story points under the DOC-07 backlog.
The Product Owner review is pending. The branch started from clean main at
PB12 merge `fa8dfcd`.

## Metric and endpoint contract

`GET /api/v1/analytics/cancellations` requires `start_date` (inclusive) and
`end_date` (exclusive). The endpoint uses the existing 740-day analytics
range limit and read-only warehouse connection. It reads the PB10 active,
committed transaction scope and date coverage in a single repeatable-read
transaction.

| Field | Definition |
| --- | --- |
| `cancellation_invoices` | Count of distinct invoice IDs in the validated cancellation class. |
| `eligible_invoices` | Count of distinct invoice IDs across validated sales and cancellations in the same range. An ID present in both classes counts once in this denominator. |
| `cancellation_signed_gbp` | Sum of signed validated cancellation line amounts. |
| `cancellation_amount_gbp` | Negative of the signed sum, following the approved positive magnitude convention. |
| `cancellation_invoice_share_percent` | 100 times cancellation invoice count divided by eligible invoice count. PostgreSQL rounds the percent to four decimal places. A zero denominator returns JSON `null`. |

The invoice share measures cancellation events among eligible invoice IDs.
The denominator excludes adjustments and free-zero records. All metrics
require DQ11-clear rows. Money is serialized as four-place GBP decimal
strings and displayed at that precision. The browser uses the percent as a
number only to draw the D3 bar.

Coverage counts selected dates by the existing warehouse states. The page
labels partially processed ranges and distinguishes committed empty windows,
committed windows with no accepted rows, unprocessed dates and dates outside
the source period. If no selected dates are committed, the page shows a
coverage message in place of zero metrics. For a committed range with zero
eligible IDs, it explicitly marks the share unavailable.

## Verification

The read-only suite reconciled the API against a separate direct query of
`retail_dw.v_active_sales`. Chrome checked the displayed values against the
live endpoint at both date scopes.

| Historical range | Processed / unprocessed dates | Cancellation IDs / eligible IDs | Signed GBP | Magnitude GBP | Invoice share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dec 1, 2009 through Dec 1 | 1 / 0 | 39 / 158 | -1,340.4700 | 1,340.4700 | 24.6835% |
| Dec 1, 2009 through Dec 3 | 2 / 1 | 52 / 286 | -1,929.3900 | 1,929.3900 | 18.1818% |

- **DOC-09 TC22** ran the production SQL over a read-only fixture. It
  returned 1 cancellation invoice out of 3 eligible IDs, GBP -10.0000
  signed, GBP 10.0000 magnitude, and 33.3333%. Additional fixture rows
  verified DQ11 exclusions and the exclusive end date. A repeated ID across
  sale and cancellation classes counted once in the denominator.
- **Backend** ran `python -m unittest discover -s tests -v` inside the API
  container. All 22 passed, including four new PB13 tests and 18 regression
  tests. The suite covered invalid dates and a processed-empty fixture and
  confirmed a null share for zero eligible IDs.
- **Frontend** ran `npm test` and `npm run build` with Node 24.15.0. All
  14 tests passed, including four new PB13 tests. The Vue TypeScript check
  and Vite production build passed.
- **Chrome** ran `npm run verify:browser` against the local Nginx gateway.
  At 1440 × 1000 it verified the production page, changing dates, partial
  coverage, and an unprocessed-only selection. Mobile emulation passed all
  15 page and width checks across five pages at 360, 390 and 430 px. Drawer
  dismissal, keyboard focus, closed drawer visibility and content width
  passed. Normal operation produced zero browser console errors.

[Desktop screenshot](evidence/pb13-cancellations-desktop.png) ·
[Mobile screenshot at 390 px](evidence/pb13-cancellations-mobile-390.png)

Live verification used the two already published historical windows. The
processed-empty window was verified by fixture. Mobile results are Chrome
viewport checks. Full-history performance remains unmeasured. PB13 is ready
for Product Owner review. Accepted progress remains **18/26 SP** for Sprint 3
and **72/93 SP** overall.

## Product Owner acceptance — 2026-12-30

The Product Owner formally accepted PB13 for **3 SP**. Sprint 3 accepted
progress then became 21/26 SP and overall core acceptance 75/93 SP. The
acceptance and final Sprint 3 totals are recorded in
[acceptance-criteria.md](acceptance-criteria.md).
