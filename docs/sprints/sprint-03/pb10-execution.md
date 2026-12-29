# PB10 — analytical SQL and query contracts

**Product Owner status: Accepted for 5 story points.** Acceptance is based on
the query contracts, DOC-09 fixtures, direct warehouse reconciliation and 14
passing automated tests recorded below. Sprint 3 accepted progress is 5/26 SP;
overall core project acceptance is 59/93 SP.

## Approved scope

DOC-07 V1.1 assigns PB10 five story points for analytical SQL grouping,
summaries and filter-query contracts (F14–F15). DOC-03 F14 requires date,
product and country aggregates with documented results and fixture agreement.
F15 requires dashboard summaries/trends compared with direct fact
aggregation. DOC-05 §§6.1–6.3 defines the active views and KPI semantics;
DOC-06 keeps analytical reads behind FastAPI and the UI; DOC-09 TC14–TC15 and
TW05 require known fixtures and independent SQL totals. The Sprint 3 readiness
checklist requires exact filter semantics, known fixtures, and actual
warehouse evidence.

PB10 implements reusable DB-API query contracts only. It does not implement
FastAPI endpoints, Vue/D3, PB12 product ranking, or PB13 cancellation-rate
presentation.

## Implementation and query contract

`pipeline/analytics/queries.py` uses named DB-API parameters (psycopg-compatible
`%(name)s`) and never interpolates user-supplied values into SQL. `fetch()`
returns row dictionaries. `by_dimension()` allows only `date`, `product`, or
`country`. Customer identifiers are not returned; only an aggregate distinct
customer count is available.

| Contract | Inputs | Output fields / behavior |
| --- | --- | --- |
| `summary(start_date, end_date_exclusive, stock_codes?, country_names?)` | Both dates optional as a pair; half-open date range `[start, end)`; optional arrays of exact product codes and country names. Empty arrays match no rows. | `eligible_lines`, `dq11_review_lines`, `dq11_unknown_lines`, `signed_amount_gbp`, `gross_sales_gbp`, `cancellation_amount_gbp`, `net_sales_gbp`, `qualifying_orders`, `identified_customers`, `cancellation_invoices`. Returns one all-zero row when no facts match. |
| `by_dimension(dimension, same filters)` | `dimension` is exactly `date`, `product`, or `country`; uses the same optional date/product/country filters. | Dimension (`full_date`; `stock_code, description`; or `country_name`) plus eligible line count, sale units, signed GBP, gross GBP, cancellation magnitude GBP, net GBP, distinct qualifying orders, known customers and cancellation invoices. Ordered by the selected dimension. Empty scope returns no group rows. |
| `date_status(start_date, end_date_exclusive)` | Required half-open range. Reads active snapshot bounds and committed batch/attempt control only. | One row per requested date: `processed`, `processed_empty` (committed zero input), `processed_no_accepted` (input but zero accepted), `not_processed`, or `outside_source`; includes source counts and nullable daily metrics. |

Summary definitions follow DOC-05: gross is `sale` amount; cancellation amount
is the positive magnitude of validated cancellation amounts; net is sale plus
cancellation amount, excluding adjustment and free-zero classes. `signed_amount`
reconciles all DQ11-clear accepted facts including those separate classes.
Orders are distinct sale invoice numbers; identified customers are distinct
non-unknown customer keys on sale lines; cancellation invoices are distinct
cancellation invoice numbers. No cancellation rate is defined in PB10; PB13
owns the approved event-ID-share presentation. Monetary values remain
PostgreSQL `numeric` / Python `Decimal`; API serialization should preserve four
decimal places and label values GBP.

The read scope starts at `v_active_transactions`, which already requires the
active source snapshot and committed batches. Every merchandise measure and
count uses only `dq11_review_status = 'clear'`. `unresolved` and `unknown` DQ11
rows are counted for disclosure but excluded from metrics; unknown is never
treated as clear. Product/country groups with no DQ11-clear records are not
returned; date buckets remain available to distinguish a processed date with
zero merchandise measures. The views and accepted KPI definitions were not
changed.

## Actual warehouse verification

Reused container `retailinsight-pb08-db-1`, PostgreSQL 18.7 on aarch64. The
active snapshot is `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`,
with data bounds 2009-12-01 through exclusive 2011-12-10. Exactly two historical
windows are committed in this development warehouse. PB10 performed only
read-only queries and did not load data, change DDL, or advance a checkpoint.

| Date | Lines | Gross GBP | Cancellation GBP | Net/signed GBP | Sale orders | Identified customers | Cancellation invoices |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2009-12-01 | 3,223 | 54,513.5000 | 1,340.4700 | 53,173.0300 | 119 | 91 | 39 |
| 2009-12-02 | 3,277 | 63,352.5100 | 588.9200 | 62,763.5900 | 115 | 94 | 13 |
| **Combined direct line scope** | **6,500** | **117,866.0100** | **1,929.3900** | **115,936.6200** | **234** | **182** | **52** |

The combined summary query matched direct aggregation of
`v_active_sales` for line counts, signed/gross/cancellation/net decimals and
all distinct counts. Date groups sum to GBP 115,936.6200 and match the existing
`v_daily_sales` rows. Product and country group signed amounts also each
reconcile to GBP 115,936.6200. The product and country filters were compared
against direct scoped view queries.

Actual country examples: United Kingdom had 6,170 eligible lines, gross GBP
103,886.3200, cancellations GBP 1,322.1900 and net GBP 102,564.1300; Japan had
only cancellation activity and net GBP -208.7500; Nigeria had net GBP
-147.0500. This preserves negative cancellation-only country totals and does
not imply countries are store locations.

All 6,500 current fact rows had clear DQ11 status; zero unresolved and zero
unknown statuses were measured. For 2009-12-01 and 2009-12-02, date status was
`processed`; 2009-12-03 was `not_processed`. No actual committed empty window
exists in this two-day active slice. A deterministic database fixture verified
the distinct `processed_empty` status.

The date-filtered unprocessed day returned a zero summary row, while the
separate status query identified it as not processed. The query result
distinguishes no facts from a completed empty batch.

## Fixture and automated tests

The fixture mirrors DOC-09 TC14–TC15: P1 sale units 5, P2 sale units 1; UK net
GBP 15, Unknown net GBP 30; gross GBP 55, cancellation magnitude GBP 10, net
GBP 45, two sale invoices and one known customer. A second fixture includes
sale, cancellation, adjustment, free-zero, unresolved DQ11 and unknown DQ11
rows; it reconciles signed amount GBP 11.5000 while including only five clear
lines in KPI inputs and reporting one unresolved plus one unknown row. A date
status fixture proves processed, processed-empty and not-processed outputs.

| Check | Result |
| --- | --- |
| PB10 unit tests (`.venv/bin/python -m unittest tests.unit.test_pb10_analytics -v`) | 6 passed |
| PB10 integration and fixture tests against existing PostgreSQL (`.venv/bin/python -m unittest tests.integration.test_pb10_analytics -v`) | 8 passed |
| Combined rerun under Python 3.12.12 | 14 passed in 0.995 s |
| PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` summary query, 6,500 rows | Planning 0.979 ms; execution 15.605 ms; shared buffers hit 40,600 |

The performance result is one warm-cache local query observation, not an API
p95 or a benchmark claim. Tests ran with the existing Python 3.12.12 virtual
environment; the query module has no new runtime dependency. The integration harness invokes
`psql` inside the existing container so no credential is copied to the host.

## Readiness and limits

PB10's SQL contracts and fixture/warehouse checks were accepted by the Product
Owner. The API interface is prepared for PB11, including parameter names,
field definitions, filtering rules, decimals and empty/status behavior. No
FastAPI route, frontend, monthly roll-up, top-product ranking endpoint,
cancellation rate, or shared UI filter state was implemented. Those remain
within PB11–PB14. The 15.605 ms warm-cache query execution is a single local
database observation, not an API p95 benchmark. Full-history analytics remain
unverified.
