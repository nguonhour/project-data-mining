# RetailInsight 15-minute presentation script

The slide content follows accepted DOC-10 V1.2. Total planned time is exactly
15:00, including the 4:15 live demo. Presenter assignments below are proposals
based on the confirmed responsibility matrix, not agreed or rehearsed team
assignments. Each slide's PowerPoint speaker notes carry a shorter prompt.

| Slide | Planned time | Proposed presenter |
| --- | ---: | --- |
| 1 | 0:45 | Heng Nguonhour |
| 2 | 1:00 | Heng Nguonhour |
| 3 | 1:15 | Chantha Mengkorng |
| 4 | 1:30 | Chantha Mengkorng and Hong Dyhengmesa |
| 5 | 1:30 | Hong Dyhengmesa |
| 6 | 1:00 | Heng Nguonhour and Hak Sengkea |
| 7 | 1:00 | Hak Sengkea |
| 8 | 1:15 | Bun Sengleang |
| 9 | 4:15 | Proposed handoffs in the live-demo guide |
| 10 | 1:30 | Heng Nguonhour |
| **Total** | **15:00** | |

## Slide 1 — RetailInsight (0:45)

**Heng:** Good morning. We are Team 15 from ITC GIC, presenting RetailInsight,
our retail sales analytics data engineering project. We built a scheduled
historical pipeline and analytics dashboard around transaction-line data. Our
central result is a reconciled, resumable local warehouse and a working
analytics product, with the limits of the measured release stated alongside
the results. Demand forecasting was an optional plan, not an implemented
feature.

## Slide 2 — The data needs a reliable path to decisions (1:00)

**Heng:** Retail rows are not automatically analytics-ready. Missing customers,
cancellations, adjustments, zero-price entries and repeated-looking lines
require explicit treatment. We set objectives around reproducible acquisition,
lineage, data quality, transaction-level publication and clear analytics. We
kept DQ review flags separate from quarantine so unusual product codes would
not be rejected just because they contain letters or symbols. The accepted
scope covers the data platform and dashboard; forecasting remains deferred.

## Slide 3 — One million source lines, two years of history (1:15)

**Chantha:** We acquired the UCI Online Retail II workbook. Its checksum is
registered as the snapshot ID and its two worksheets contain 1,067,371 lines.
The profiled calendar has 739 daily windows: 604 populated and 135 empty.
There are 5,304 distinct product codes and 43 countries. Customer ID is
missing on 243,007 lines, so we preserve source nulls and use the approved
unknown dimension member downstream. The workbook is attributed to UCI under
CC BY 4.0. This is historical transaction data, not a live feed.

## Slide 4 — Historical data is processed as scheduled batches (1:30)

**Chantha:** We registered the source and made canonical Parquet partitions
without changing the original workbook. **Hong:** Airflow selects the next
chronological half-open window from the durable warehouse checkpoint and
assigns batch and attempt identities. PySpark validates and transforms that
partition. Accepted and quarantined rows are reconciled before publication.
The Airflow DAG has eight tasks; an accelerated scheduler-triggered demo was
observed. Midnight daily execution is configured but was not observed. The
179-window PB15 backfill was direct pipeline execution, not an Airflow run.

## Slide 5 — The fact table preserves transaction-line lineage (1:30)

**Hong:** Each accepted fact represents one transaction line and references
date, product, customer and country dimensions. We keep snapshot, source row,
batch and attempt lineage. PostgreSQL generates the decimal amount from
quantity and unit price. Control records preserve checkpoint and recovery
state. Merchandise views apply DQ11 eligibility, and money stays exact as
numeric data. Unknown customer/country members are explicit. The signed total
reported for accepted facts is a reconciliation measure, not a label for
merchandise revenue.

## Slide 6 — The dashboard reads committed analytics through the API (1:00)

**Heng:** FastAPI exposes aggregate read-only contracts for Overview, Sales
Trend, Top Products, Countries and Cancellations. **Hak:** Vue and D3 render
these on five responsive pages. Shared date and product filters use the same
state across pages; monetary values are not re-summed using frontend floats.
The UI distinguishes partial and unprocessed dates from processed zeroes. The
screenshots here are accepted browser evidence from the original 6,500-fact
two-day development database; they are not expanded-warehouse screenshots.

## Slide 7 — Forecasting was deferred from the core release (1:00)

**Hak:** DOC-08 and the backlog defined forecasting as optional work. The team
prioritized the complete core data path, quality controls, warehouse and
dashboard. We did not train a forecast model or calculate MAE/RMSE, and no
predicted values appear in the application. The future plan is to revisit that
scope only after core acceptance and a capacity review. This keeps our result
claims aligned with implemented evidence.

## Slide 8 — The bounded release reconciles, and the API was optimized (1:15)

**Bun:** In the PB15 isolated replay, 216,258 unique source rows across 179
committed windows reconcile to 216,257 facts and one quarantined cancellation
sign conflict. The accepted signed amount is GBP 3,917,643.5710; the remaining
560 windows are deferred. The checkpoint is May 29, 2010. **Bun:** A 50,000-row
transform took 4.752 seconds after Spark startup. The expanded-warehouse API
benchmark improved from 5,375.07 to 458.33 milliseconds overall p95. Those
measurements are single-user local benchmarks, not concurrency or full-history
performance claims.

## Slide 9 — Live demonstration (4:15)

Use the time/action sequence in the [live-demo guide](live-demo-guide.md).
The expanded read-only API at `localhost:8089` is ready and its bounded
warehouse values reconcile with PostgreSQL. Before showing the dashboard,
complete the five-page Chrome walkthrough and capture expanded-scope
screenshots. The browser-control bridge was unavailable during preparation;
if the visual check remains incomplete at rehearsal, state that limitation
and use the saved, scope-labelled evidence. Do not present `localhost:8088` as
the 216,257-fact application.

## Slide 10 — The accepted result is bounded and explicit (1:30)

**Heng:** RetailInsight has accepted PB01 through PB15. It provides immutable
source registration, lineage, scheduled batch orchestration, transformation,
quality reporting, transactional warehouse publication and filtered analytics.
The verified local release has 179 of 739 windows, with resumable progress
preserved. Full-history replay, independent-machine setup, cold-start and
concurrent performance, and ordinary midnight execution remain unverified.
Our remaining release work is PB16 review, the expanded dashboard browser
walkthrough, and the actual presentation/rehearsal. Thank you.
