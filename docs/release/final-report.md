---
title: "RetailInsight"
subtitle: "Retail Sales Analytics and Demand Forecasting Using a Data Warehouse and Automated ETL Pipeline"
author:
  - "Institute of Technology of Cambodia — GIC"
  - "Course: Data Engineering and Management"
  - "Lecturer: NGIN Kimlong"
  - "Team 15: Heng Nguonhour (e20221565) · Chantha Mengkorng (e20221526)"
  - "Bun Sengleang (e20220889) · Hong Dyhengmesa (e20220997) · Hak Sengkea (e20220175)"
date: "30 December 2026"
---

# Executive summary {.unnumbered}

RetailInsight is a data engineering project that turns historical retail
transaction lines into reconciled warehouse records and interactive sales
analytics. The implementation uses the UCI Online Retail II dataset, immutable
source registration, canonical Parquet partitions, Apache Airflow historical
batch orchestration, PySpark validation and transformation, transactional
PostgreSQL publication, read-only FastAPI analytics, and a Vue 3/D3.js
dashboard.

The acquired source contains **1,067,371 transaction lines** across **739
calendar windows**: **604 populated** and **135 empty**. The verified local
release warehouse contains **179 committed windows**, with **216,258 unique
source rows reconciled** as **216,257 accepted facts and one quarantined
record**. Accepted facts sum to **GBP 3,917,643.5710 in signed transaction
amount**. This amount includes the signed values of accepted transaction
classes; it is not a merchandise-revenue KPI. The remaining **560 windows are
deferred** and resumable. The full acquired dataset and partially published
warehouse are distinct project states.

PB15 measured a 50,000-row PySpark transform at **4.752 seconds after Spark
startup** against the approved 300-second local target. On the expanded
216,257-fact warehouse, the equivalent five-route HTTP benchmark improved
from **5,375.07 ms overall p95** to **458.33 ms**, a **91.5% reduction**. All
five routes met the approved 3,000-ms local target. These are bounded,
single-user local measurements; they do not establish concurrent, cold-start,
distributed, or full-history performance.

PB01–PB15 are accepted. The PB16 deliverables in this package are prepared for
Product Owner review; PB16 is **not yet accepted**. The original dashboard on
port 8088 remains connected to the separate two-day, 6,500-fact development
warehouse. A PB16 demo profile now mounts the preserved expanded PB15 volume;
a dedicated, least-privilege read-only role was created without changing the
development role. The gateway at port 8089 and API readiness returned HTTP 200,
and live API aggregates reconciled to read-only SQL. The browser-control
connection was unavailable during this verification, so page-by-page UI
behavior and new expanded-warehouse screenshots remain unverified. The guide
contains manual browser steps and a clearly scope-labeled evidence fallback.

# Introduction and objectives

## Problem statement

Retail transaction systems capture invoices, product codes, quantities,
timestamps, unit prices, customer identifiers, and countries. Their records
may include missing customer information, cancellation invoices, adjustments,
zero-price lines, duplicate-looking transactions, and ambiguous product
codes. A decision-support product needs explicit metric definitions, durable
lineage, repeatable processing, and a clear distinction between processed
empty dates and dates that have not been processed.

## Business and technical objectives

The project objectives are to select and attribute a real licensed dataset;
retain an immutable source; implement repeatable scheduled historical batch
processing; validate and transform records with PySpark; publish a transaction-line
star schema in PostgreSQL; provide API-backed sales, product, country, and
cancellation analytics; and verify retry, reconciliation, and release behavior.
Forecasting was an optional objective and was deferred from this core release.

## Scope and delivery status

The accepted core scope is 93 story points: Sprint 1 25/25, Sprint 2 29/29,
Sprint 3 26/26, and Sprint 4 8/13. Thus **88/93 core points are accepted**.
PB16 is the remaining 5-point item. Optional PB17–PB19 forecasting work (13
points) is separate and has not been implemented. No forecasting accuracy,
model, or predicted result is claimed.

# Dataset and methodology

## Source selection and attribution

The source is **Online Retail II**, UCI Machine Learning Repository, DOI
[10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D). The official dataset page is
<https://archive.ics.uci.edu/dataset/502/online+retail+ii>. The dataset license
is Creative Commons Attribution 4.0 International (CC BY 4.0); attribution and
license terms are recorded in the source manifest. The project preserves the
original workbook unchanged.

The registered workbook is `online_retail_II.xlsx`, **45,622,278 bytes**,
SHA-256 and snapshot ID
`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`.
It has sheets `Year 2009-2010` (525,461 rows) and `Year 2010-2011` (541,910
rows), both with headers Invoice, StockCode, Description, Quantity,
InvoiceDate, Price, Customer ID, and Country. The manifest records acquisition
time and actual sheet metadata.

## Source profile

| Profile measure | Verified source result |
| --- | ---: |
| Transaction lines | 1,067,371 |
| Distinct invoices | 53,628 |
| Distinct products | 5,304 |
| Known customers | 5,942 |
| Countries | 43 |
| Invoice date range | 2009-12-01 07:45 through 2011-12-09 12:50 |
| Daily calendar windows | 739 |
| Populated / empty windows | 604 / 135 |
| Invalid non-missing quantity, price, or timestamp parses | 0 / 0 / 0 |
| Missing customer IDs | 243,007 (22.766873%) |
| Missing descriptions | 4,382 (0.410541%) |
| Negative quantities / zero unit prices | 22,950 / 6,202 |
| Potential duplicate groups / rows involved / excess candidates | 32,907 / 67,242 / 34,335 |

Quantity ranged from −80,995 to 80,995; unit prices ranged from GBP −53,594.3600
to GBP 38,970.0000. These extremes are review signals, not proof of invalid
transactions. The workbook contains 19,494 lines with a case-insensitive `C`
invoice prefix. The profile reported one C-prefixed row with non-negative
quantity and five negative-price rows. All source rows remain represented in
the acquired/staged data.

## Scheduled batch decision

The dataset is historical and finite; there is no live transaction feed.
RetailInsight therefore uses scheduled batch processing. Airflow selects
chronological windows from a durable PostgreSQL replay checkpoint. Its daily
midnight UTC schedule is configured but an ordinary midnight trigger was not
observed. A scheduler-triggered accelerated demonstration was observed. The
accelerated schedule is an operational demo setting, not a claim of real-time
processing.

# Requirements and data quality

## Scope controls

The implementation follows the approved DOC-03 core feature catalogue, DOC-04
pipeline design, DOC-05 PostgreSQL design, DOC-06 architecture, DOC-07 backlog,
and DOC-09 test and data-quality plan. PB01–PB15 acceptance records are the
evidence authority for implemented scope. No warehouse migration or KPI
definition was changed during PB16.

## Canonical mapping and lineage

The eight workbook headers map to `invoice_no`, `stock_code`, `description`,
`quantity`, `invoice_date`, `unit_price`, `customer_id`, and `country`.
Canonical Parquet adds `snapshot_id`, source worksheet, one-based physical
source row number, deterministic `row_id`, and original-value JSON. Stable row
identity derives from the snapshot, worksheet, and physical row number. Source
nulls are preserved; missing customer IDs are not fabricated.

## Transformation and DQ decisions

PB06 rule version `pb06-v1.2.0` is accepted. Required identifiers and invalid
timestamps/numerics are quarantined with explicit reason codes. Missing
customers are retained and map to the approved unknown dimension member during
publication. A case-insensitive C invoice prefix identifies a cancellation
candidate; a cancellation sign conflict is quarantined. Non-C negative
quantities and negative prices remain adjustment candidates. Zero-price or
zero-quantity valid records remain classified separately as free/zero records.
Duplicate candidates are flagged but never automatically removed.

DQ11 is a review flag, not a digit-only product validity rule. Unusual product
code strings are preserved with original values; no unapproved product
category or invalid-code list is inferred. Unresolved DQ11 rows remain
available for audit and are excluded from merchandise KPIs by the approved
warehouse views. DQ12 reconciles source input to accepted plus quarantined
rows at each bounded processing step.

## Reconciliation meaning

For the release scope, **216,258 = 216,257 + 1** exactly, with unique source
row IDs reconciled across accepted and quarantined output. The accepted signed
amount is **GBP 3,917,643.5710**. It is a signed accepted-fact reconciliation
measure, not gross sales or merchandise revenue. Merchandise gross sales,
cancellation magnitude, and net sales use the definitions in the approved
PB10 SQL contract and PB07 DQ11-aware views. Those measures include only
eligible DQ11-clear rows; sale and cancellation classes are treated separately;
adjustment/free-zero lines are not silently folded into net merchandise sales.

# System architecture and implementation

## Implemented architecture

The source and processing architecture is shown below. This is the implemented
component path. The PB16 expanded-volume demo API is now ready at loopback
port 8089; browser page verification remains pending.

![RetailInsight implemented batch and analytics path](assets/architecture.png)

## Historical ETL and replay

PB03 registered the source and checksum. PB04 converted the workbook once to
canonical Parquet and profiled it. PB05 established chronological half-open
daily windows, deterministic batch IDs, distinct attempt IDs, replay state,
empty-window behavior, and source-row lineage. PB06 transforms one selected
partition per attempt into `clean.parquet`, `quarantine.parquet`,
`dq_report.json`, and `output_manifest.json`. PB08 validates artifacts and
publishes accepted rows transactionally. PB09 orchestrates these components in
an Airflow DAG. Failed publication leaves the durable checkpoint unchanged;
retry creates a new attempt but retains batch identity.

The PB15 direct replay uses this accepted processing path on a separate
warehouse. It completed 179 successive windows to the May 29, 2010 checkpoint.
It did not modify the original development warehouse or use Airflow as the
replay driver. This is direct historical replay evidence. PB09's actual
scheduler-triggered demonstration is separately recorded and is not the same
execution.

## PySpark transformation

PySpark 4.0.3 ran with Python 3.12.12 and Temurin Java 21 on Apple Silicon.
The accepted 50,000-row benchmark read a deterministic sample from 28 staged
date partitions, transformed and validated it, reconciled row IDs, and wrote
clean/quarantine Parquet after Spark startup. It completed in 4.752 seconds;
50,000 rows were accepted, none quarantined, 1,053 duplicate candidates were
retained, and signed amount was GBP 972,147.0400. This is a multi-date
throughput benchmark, not a single daily-window publication test.

## PostgreSQL warehouse and analytical marts

The approved PostgreSQL migrations create `retail_control`, `retail_stage`,
and `retail_dw`. The control schema tracks snapshots, batches, attempts, and
checkpoints. The warehouse uses a transaction-line `fact_sales` table with
date, product, customer, and country dimensions. `sales_amount` is generated
from quantity × unit price using exact PostgreSQL numeric arithmetic. Source
row identity and snapshot/batch/attempt lineage remain on facts. Unknown
customer and country members are explicit dimension records.

![Approved transaction-line star schema](assets/star-schema.png)

Migration 002 adds the DQ11-aware active transaction and merchandise views
without altering migration 001. PB07 and PB08 tests verified schema objects,
constraints, generated decimal amount, migration recognition, staging
compatibility, transactional publication, rollback, retries and idempotent
source identity. No full historical load was performed in PB07/PB08.

## Airflow orchestration

The Airflow 3.2.2 DAG has eight tasks and uses the PostgreSQL durable checkpoint
to assign the next historical window; Airflow execution dates are not treated
as retail event dates. The DAG configuration uses catchup disabled, one active
run, two retries, daily midnight UTC standard schedule, and an accelerated
every-minute demo schedule. The standard trigger remains unobserved. A
scheduler-triggered demo run succeeded; full-history scheduler operation and
distributed execution are not verified.

## FastAPI and Vue/D3 dashboard

FastAPI exposes a read-only API for health/readiness and Overview, Sales Trend,
Top Products, Countries, and Cancellations analytics. Requests are parameterized;
dates use inclusive start/exclusive end. Product and country filters are
optional. Money remains four-place decimal strings over JSON and is not summed
in frontend binary floating point. Date coverage differentiates processed,
processed-empty, processed-no-accepted, not-processed and outside-source
dates. The API does not expose individual customer IDs.

Vue 3, TypeScript, Vite and D3.js present the five analytics pages using the
shared date/product filter state. Loading, error, empty and unprocessed states
are distinct. The responsive mobile drawer hides fully when closed, overlays
content when open, and supports dismissal. PB14 verified the filter and
overview chart consistency and 15 page/viewport checks. Captured product,
country and cancellation screenshots are retained in Sprint 3 evidence.

## UI evidence and data scope

The screenshots below are actual captures from the accepted PB11–PB14 browser
checks. Those live browser checks used the original development warehouse
(6,500 facts across December 1–2, 2009); they are UI/filter evidence and are
not screenshots of the expanded PB15 database. During PB16 the expanded
warehouse API returned live responses through port 8089, but the browser-control
client did not connect, so no expanded-warehouse browser screenshots are
claimed.

![Accepted overview dashboard capture](../sprints/sprint-03/evidence/pb11-dashboard-desktop.png)

![Accepted product analytics capture](../sprints/sprint-03/evidence/pb12-products-desktop.png)

![Accepted country analytics capture](../sprints/sprint-03/evidence/pb12-countries-desktop.png)

![Accepted cancellation analytics capture](../sprints/sprint-03/evidence/pb13-cancellations-desktop.png)

# Testing and evaluation

## Method

Verification combines fixture-based unit tests, isolated PostgreSQL integration
tests, direct read-only warehouse reconciliation, API and frontend tests,
production builds, browser interaction and mobile viewport checks, and actual
bounded batch executions. Each result is qualified by its input size, database
scope, environment, request mix and run mode. Suite counts overlap and are not
added into a single coverage total.

## Selected actual results

| Verification | Observed result | Qualification |
| --- | --- | --- |
| PB06 Spark transform fixtures | 10 passed | PB06 v1.2.0 rules; no full snapshot run in this suite |
| PB07 warehouse integration | 6 passed | Fresh isolated DB; migrations 001 and 002 |
| PB08 publication/recovery | 2 passed | Isolated fixture scope; rollback/retry/idempotence/empty/exhaustion |
| PB09 DAG configuration | 1 passed | DAG/task/schedule policy test |
| PB10 live warehouse integration | 8 passed | Read-only current development warehouse |
| FastAPI suite | 26 passed | Current-source container at PB15 final verification |
| Frontend Vitest | 19 passed | Three test files, Node 24.15.0 |
| Vue typecheck and production build | Passed | Node 24.15.0 Docker runtime |
| Browser checks | Passed; 0 normal-operation errors | Five pages at 360, 390, and 430 px: 15 combinations |
| PB15 bounded historical audit | 179 windows; exact row-ID reconciliation | 216,258 source = 216,257 accepted + 1 quarantine |

The test matrix is in [Sprint 4 test traceability](../sprints/sprint-04/test-traceability.md)
and command-level output is in [PB15 test results](../sprints/sprint-04/test-results.md).
No full-history product test is inferred from fixtures or a partial replay.

## Data-quality and recovery results

All 179 committed windows reconciled on the isolated PB15 volume. The accepted
fact set contains 216,257 distinct source row IDs; the one rejected source row
is retained in quarantine with its reason. Accepted-fact signed amount is GBP
3,917,643.5710. Of accepted facts, **216,196 are DQ11-clear, 61 are unresolved,
and zero are unknown**. All 61 unresolved lines remain in the warehouse for
reconciliation and review, and the merchandise views exclude them. The
checkpoint is May 29, 2010; 560 historical windows remain. PB08/PB09 fixture
evidence covers failure rollback, new-attempt retry, duplicate prevention,
checkpoint semantics, empty windows, exhaustion and lost-acknowledgement
recovery. Those tests do not mean all historical dates have been published.

A separate read-only SQL/API check over `[2009-12-01, 2010-05-29)` returned
GBP 4,195,183.5210 gross eligible sales, GBP 219,109.9400 cancellation
magnitude, and GBP 3,976,073.5810 net merchandise sales. The cancellation
contract returned 2,037 cancellation invoices of 10,628 eligible sale or
cancellation invoices (19.1664%). These merchandise metrics are distinct from
the GBP 3,917,643.5710 signed amount over every accepted fact. DQ11 review rows
were excluded from the listed merchandise measures.

# Performance investigation and optimization

## TN03 benchmark

The TN03 benchmark selected exactly 50,000 checksum-verified staged source
rows deterministically across 28 populated date partitions. Timed work began
after Spark startup and included Parquet read/selection, PB06 transform, DQ12
row and unique-ID checks, and clean/quarantine Parquet writes. The benchmark
excluded PostgreSQL publication, Airflow and network transfer. The actual
time was **4.752 s**, against the approved **≤300 s** target. The result is
well inside the target for this documented sample; a 50,000-row single-day
publication was not tested.

## TN04 benchmark and remediation

The equivalent expanded-warehouse benchmark used 216,257 committed facts and
the half-open range `[2009-12-01, 2010-05-29)`, no product/country filter,
five analytical routes, five warmups per route, 20 measured requests per
route, one sequential client, full response-body timing through Nginx, and
nearest-rank p95. All 125 requests including warmups returned HTTP 200.

| Route | Baseline p95 | Optimized p95 | Change |
| --- | ---: | ---: | ---: |
| Overview | 5,588.99 ms | 473.61 ms | −91.5% |
| Sales Trend | 3,193.82 ms | 109.59 ms | −96.6% |
| Top Products | 2,679.64 ms | 66.54 ms | −97.5% |
| Countries | 2,419.62 ms | 54.34 ms | −97.8% |
| Cancellations | 747.29 ms | 146.28 ms | −80.4% |
| **Overall** | **5,375.07 ms** | **458.33 ms** | **−91.5%** |

The first plan review found redundant work: the coverage query calculated
daily money it did not return, and chart queries calculated distinct counts
not required by charts. Removing those aggregates was insufficient; the
intermediate p95 remained 5,117.90 ms. `EXPLAIN (ANALYZE, BUFFERS)` then showed
slow generic prepared plans repeatedly scanning the existing snapshot/product/date
index 4,165 times. Disabling automatic server-side preparation for the
read-only API pool allowed request-specific PostgreSQL plans. It added planning
work but avoided repeated generic-plan scans. No index, schema, warehouse data,
checkpoint or cache was changed. All optimized route p95 values were under
the approved **3,000 ms local target**.

No concurrency, cold-start, distributed, or full-history API benchmark was
run. Benchmark details and intermediate results are retained in the
[performance report](../sprints/sprint-04/performance-report.md).

# Project management and team contribution

Team 15 planned four one-week sprints, 25 person-hours weekly and 100
person-hours total. Story points are relative effort and are not converted to
hours or historical velocity.

| Sprint | Accepted / planned | Theme |
| --- | ---: | --- |
| Sprint 1 | 25/25 | Project baseline, environment, acquisition, profiling, replay foundation |
| Sprint 2 | 29/29 | PySpark, PostgreSQL warehouse, transactional publication, Airflow integration |
| Sprint 3 | 26/26 | Analytical contracts, FastAPI, Vue/D3 pages, cancellation analytics, shared filters |
| Sprint 4 | 8/13 | System verification and quality; PB16 final deliverables pending acceptance |
| **Core total** | **88/93** | PB01–PB15 accepted; PB16 pending |

Confirmed responsibilities are recorded in the accepted team register.

| Member | Student ID | Confirmed responsibility |
| --- | --- | --- |
| Heng Nguonhour | e20221565 | Product Owner and Developer; architecture, integration, backend API |
| Chantha Mengkorng | e20221526 | Developer; dataset engineering, acquisition, profiling, ingestion |
| Bun Sengleang | e20220889 | Developer; PySpark ETL, transformation, data quality |
| Hong Dyhengmesa | e20220997 | Scrum Master and Developer; PostgreSQL warehouse, Airflow |
| Hak Sengkea | e20220175 | Developer; dashboard, machine learning, evaluation |

All members participate in testing, documentation, and integration. Slide
speaker allocations are proposals based on these responsibilities; no
rehearsal, presenter attendance, or presentation assignment is asserted.

# Risks, limitations and future work

- **Partial historical publication:** only 179 of 739 windows are committed;
  560 remain deferred. The checkpoint and volume are preserved for resumption.
- **Reproducibility boundary:** the clean checkout and pinned runtime were
  verified on the existing Mac, not an independent team machine.
- **Performance boundary:** TN03 and TN04 are local single-user samples. Cold
  startup, concurrency, distributed operation, and full-history performance
  remain unverified.
- **Scheduling boundary:** accelerated scheduler-triggered evidence exists;
  ordinary midnight scheduling was configured but not observed.
- **Live demo verification:** the current `localhost:8088` UI points to the
  6,500-fact development database. A separate PB16 stack now uses a dedicated
  read-only demo role and exposes the expanded warehouse through loopback
  `localhost:8089`; readiness and API/SQL aggregates pass. Browser page,
  filter/reset, chart interaction, and expanded-data screenshot checks remain
  unverified because the browser-control client was unavailable. No warehouse
  data or replay checkpoint was changed.
- **Product limitations:** the dataset is historical transaction data; it has
  no inventory balances or margin, and the solution does not forecast demand.
  Optional forecasting is deferred.
- **Administrative delivery:** lecturer submission date remains unconfirmed.
  No Sprint 4 retrospective, rehearsal attendance, lecturer approval, or
  administrative closure is claimed.

Future work can resume the remaining windows, benchmark the completed warehouse
under approved conditions, verify on a second machine, observe normal schedule
execution, and consider forecasting only after the accepted core release and
capacity review.

# Conclusion

RetailInsight delivers an accepted core data pipeline and analytics product:
registered immutable data, lineage-preserving historical processing, explicit
quality outcomes, transactional publication, a PostgreSQL star schema, API
contracts, and a responsive browser dashboard. The verified local release
reconciles 216,258 processed source records across 179 windows while preserving
the remaining replay scope. Performance remediation reduced measured overall
HTTP p95 by 91.5% under the stated local benchmark. These results support the
accepted bounded release and do not imply full-history, distributed, or
concurrent verification. PB16 deliverables are prepared for review; Product
Owner acceptance remains outstanding.

# Submission package

| Deliverable | Editable or operational source | Export / evidence |
| --- | --- | --- |
| Academic report | This Markdown source, `final-report.md` | `RetailInsight_Final_Report.pdf` |
| Presentation | Editable `RetailInsight_Presentation.pptx` with speaker notes | `RetailInsight_Presentation.pdf` |
| Speaking plan | `presentation-script.md` | DOC-10 timing totals 15:00, including a proposed 4:15 demonstration |
| Demonstration | `live-demo-guide.md` and `infra/backend/compose.pb16-demo.yaml` | Expanded API at loopback 8089 and database reconciliation verified; browser walkthrough and screenshots pending |
| Rehearsal | `rehearsal-checklist.md` | Pending; no rehearsal result is claimed |
| Release handoff | `final-release-checklist.md` and `final-project-acceptance.md` | Prepared for Product Owner review, not accepted |

<div class="page-break"></div>

# References {.unnumbered}

1. Chen, D. (2012). *Online Retail II*. UCI Machine Learning Repository.
   DOI: [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D). Dataset page:
   <https://archive.ics.uci.edu/dataset/502/online+retail+ii>. License:
   [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
2. RetailInsight Team 15. DOC-01 Project Charter, V1.2 accepted; DOC-02
   Dataset Analysis, V1.1; DOC-03 Requirements and Feature Catalogue, V1.1;
   DOC-04 Data Pipeline Design, V1.1.
3. RetailInsight Team 15. DOC-05 Data Warehouse Design, V1.1 and PostgreSQL
   Schema companion V1.0; DOC-06 System Architecture, V1.1.
4. RetailInsight Team 15. DOC-07 Project Management Plan, V1.2 accepted;
   DOC-08 ML Experiment Plan, V1.1; DOC-09 Testing and Data Quality Plan,
   V1.1; DOC-10 Final Report and Presentation Framework, V1.2 accepted.
5. RetailInsight Team 15. PB03–PB15 execution evidence and acceptance
   records. Repository paths are indexed in [`docs/README.md`](../README.md).

<div class="page-break"></div>

# Appendix A. Release figures and definitions {.unnumbered}

| Figure | Value | Meaning |
| --- | ---: | --- |
| Registered source | 1,067,371 | Both workbook worksheets, all source lines |
| Source calendar | 739 windows | 604 populated plus 135 empty dates |
| PB15 processed source rows | 216,258 | Unique source records in 179 committed windows |
| Accepted facts / quarantine | 216,257 / 1 | Exact DQ12 source reconciliation |
| Accepted signed amount | GBP 3,917,643.5710 | Signed accepted fact sum; not a merchandise-revenue KPI |
| Remaining replay | 560 windows | Deferred; checkpoint remains resumable at May 29, 2010 |
| TN03 | 4.752 s | 50,000-row multi-date transform after Spark startup |
| TN04 overall p95 baseline / optimized | 5,375.07 / 458.33 ms | Same expanded warehouse and stated request protocol |

<div class="page-break"></div>

# Appendix B. Deliverable and evidence references {.unnumbered}

- [Team and document registers](../baseline/README.md)
- [Sprint 1 evidence](../sprints/sprint-01/execution-report.md)
- [Sprint 2 execution report](../sprints/sprint-02/execution-report.md)
- [Sprint 3 execution report](../sprints/sprint-03/execution-report.md)
- [PB15 final execution evidence](../sprints/sprint-04/pb15-execution.md)
- [PB15 traceability matrix](../sprints/sprint-04/test-traceability.md)
- [PB15 performance report](../sprints/sprint-04/performance-report.md)
- [PB15 release readiness](../sprints/sprint-04/release-readiness.md)
- [PB16 execution evidence](../sprints/sprint-04/pb16-execution.md)
- [Final project acceptance handoff](final-project-acceptance.md)
- [PB16 live demonstration guide](live-demo-guide.md)
