# PB15 performance report

All measurements are local and single-user unless stated. The Product Owner
confirms that all five Team 15 members approved the TN03/TN04 targets below.
They are accepted local targets, not claims about distributed or concurrent
service-level performance.

## TN03 — 50,000-row transform benchmark

| Field | Observed |
| --- | --- |
| Host | Apple Silicon MacBook Pro, macOS 26.0, `arm64` |
| Runtime | Python 3.12.12, PySpark 4.0.3, Py4J 0.10.9.9, Temurin Java 21; local[2], shuffle partitions 8 |
| Input | Exactly 50,000 real source rows selected deterministically from checksum-verified staged Parquet across 28 non-empty dates (2009-12-01 to 2010-01-11); 52,304 source rows available in those partitions before the limit |
| Included | Parquet read/selection, PB06 transform, DQ12/count and unique-ID checks, writing clean and quarantine Parquet |
| Excluded | Spark session startup (TN03 says after startup), PostgreSQL publication, Airflow, network transfer and full snapshot checksum scan |
| Actual | 4.752 seconds after Spark startup; 50,000 accepted, 0 quarantined, 1,053 duplicate candidates retained; signed GBP 972,147.0400 |
| Approved target | ≤300 seconds; Product Owner confirmed all five team members approved the target. |

This is a 50,000-row throughput benchmark over a multi-date selection. No
single source daily partition reaches 50,000 rows (largest recorded partition
is 7,756), so it is not a production daily-window publication benchmark.

## TN04 — HTTP API sample

| Field | Observed |
| --- | --- |
| Route mix | 20 measured each: overview, sales trend, top products, countries and cancellations |
| Warmups/sample | 5 warmups each (25 total), then 100 measured requests, sequential concurrency 1 |
| HTTP | 125/125 responses HTTP 200 |
| p50 / p95 | 19.03 ms / 24.84 ms; nearest-rank sample percentiles |
| min / max | 2.01 ms / 25.74 ms |
| Data/config | Local Nginx → FastAPI → PostgreSQL; 6,500 facts, 38 matching 85123A lines; date range Dec 1 inclusive to Dec 4 exclusive; local ARM64 host |
| Approved target | p95 ≤3,000 ms under the documented local benchmark conditions; Product Owner confirmed all five team members approved the target. |

This sample does not measure concurrency, cold database startup, large-result
API behavior or a distributed deployment.

## Analytical SQL execution

For the PB10 `summary` contract with product `85123A` and dates Dec 1
inclusive to Dec 4 exclusive, 5 warmups and 25 `EXPLAIN (ANALYZE, FORMAT
JSON)` executions ran in one read-only PostgreSQL session. Database plan
execution time (separate from client/network/API latency) was p50 **0.165
ms**, nearest-rank p95 **0.204 ms**, min 0.147 ms and max 0.234 ms. The query
used the bounded 6,500-fact warehouse. This tiny local warm-cache result is
not a full-history benchmark or HTTP response time.

## Carried-forward actual PB09 timings

The accepted December 2 Airflow run measured 16.106 s total DAG runtime,
6.558 s Spark, 0.159 s staging transaction and 0.245 s publication
transaction. The scheduler-triggered demo run measured 17.998 s. These
published measurements are carried forward from PB09, not reproduced in this
PB15 run. They apply to bounded historical/fixture runs only.

## Not measured in PB15

Full 739-window backfill duration, end-to-end publication for 50,000 rows,
full-history analytical query performance, concurrent API p95, memory/CPU
utilization, and distributed deployment. The one PB10 15.605 ms warm-cache
SQL observation remains a single query observation, not API p95.

## Final verification on the expanded warehouse

This section preserves the original expanded-warehouse baseline and is
followed by the equivalent remediation retest below. The final accepted
result is the optimized 458.33 ms overall p95, not the baseline value.

The proposed local acceptance thresholds remain subject to confirmed team
approval. TN03 is ≤300 seconds after Spark startup for the documented
50,000-row transform scope. Its previous 4.752-second measurement is retained.
TN04 is HTTP p95 ≤3 seconds under the documented local request conditions.

The expanded sample used Nginx → FastAPI → PostgreSQL on the same Mac, with
216,257 committed facts after replay was stopped. Every request selected
the complete loaded range [2009-12-01, 2010-05-29), with no product or
country filter and default route options. A single client rotated through
the five routes sequentially at concurrency 1. Each route received five
warmups followed by 20 timed requests, with timings through complete body
read. Percentiles use nearest rank.

| Route | Measured n | p50 (ms) | p95 (ms) | HTTP 200 including warmups |
| --- | ---: | ---: | ---: | ---: |
| Overview | 20 | 3,340.61 | 5,588.99 | 25/25 |
| Sales Trend | 20 | 1,066.42 | 3,193.82 | 25/25 |
| Top Products | 20 | 64.59 | 2,679.64 | 25/25 |
| Countries | 20 | 55.02 | 2,419.62 | 25/25 |
| Cancellations | 20 | 711.22 | 747.29 | 25/25 |
| **Overall** | **100** | **860.72** | **5,375.07** | **125/125** |

The overall sample, Overview and Sales Trend exceeded the proposed 3-second
target. Treat this as an open performance deviation for the broad local
range. The earlier 24.84 ms sample used a small warehouse, selected product,
and three-day range, so these observations do not isolate the effect of
warehouse size. No concurrent, distributed or full-history API benchmark
was run. Replay duration and resumption details are in the
[final verification record](final-release-verification.md).

## TN04 remediation

The initial SQL profiles used `EXPLAIN (ANALYZE, BUFFERS)` with the
read-only API role and the exact broad benchmark range. The original
coverage contract took 684.420 ms, scanned facts twice via the daily view
and wrote 690 temporary blocks. API coverage now uses the same control
records without the daily view. The control-only plan took 18.347 ms,
touched 32 shared buffers and wrote no temporary blocks. The original
daily grouping took 359.885 ms and wrote 1,925 temporary blocks for
sorting and distinct aggregates. The money-only chart plan took 114.870 ms
and wrote no temporary blocks. The source metadata query was about 42–50 ms
in literal plans and still scans facts for the latest published event date.
Summary uses one broad fact scan and preserves exact distinct aggregates.

The first HTTP retest after reducing SQL work still measured 5,117.90 ms
overall p95. In a separate in-process Overview profile with five warmups
and five measurements, median pool checkout plus read-only setup was
0.19 ms, response model serialization 0.19 ms, and whole TestClient
request 467.18 ms. Median SQL calls were 33.06 ms for metadata, 326.04 ms
for summary, 12.45 ms for coverage and 96.46 ms for chart totals.
These timings exclude Nginx and are distinct from the HTTP benchmark.

Forced generic plans reproduced slow execution even with all reads served
from shared buffers. The generic summary plan took 4,148.631 ms with
251,488 shared hits. The generic money-only daily plan took 4,694.826 ms
with 1,794,588 shared hits. Both used 4,165 repeated scans of the existing
snapshot/product/date fact index. The custom summary plan was about 369 ms.
PostgreSQL reported automatic analysis for facts, batches and attempts.
Automatic server-side preparation was disabled for the read-only API pool
so PostgreSQL can plan against the request's actual parameters. The
[decision record](../../decisions/pb15-analytics-performance.md) describes
the tradeoff and preserves the established change control history.

### Final equivalent HTTP retest

The final run used the same 216,257 committed facts, [2009-12-01,
2010-05-29) range, no product or country filter, unchanged default route
options, sequential concurrency 1, and nearest-rank p95. Each route had
five warmups and 20 measured requests. Timing included the full response
body through Nginx. All 125 responses were HTTP 200.

| Route | Baseline p95 (ms) | SQL-only retest p95 (ms) | Final p95 (ms) |
| --- | ---: | ---: | ---: |
| Overview | 5,588.99 | 5,327.58 | 473.61 |
| Sales Trend | 3,193.82 | 2,673.17 | 109.59 |
| Top Products | 2,679.64 | 2,893.52 | 66.54 |
| Countries | 2,419.62 | 2,625.08 | 54.34 |
| Cancellations | 747.29 | 2,816.08 | 146.28 |
| **Overall** | **5,375.07** | **5,117.90** | **458.33** |

Final overall p50 was 104.02 ms. Every route and the overall sample meet
the 3,000 ms target in this warmed local configuration. No cold-start,
concurrent or full-history benchmark was run.
