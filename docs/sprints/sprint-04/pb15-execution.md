# PB15 — system testing and quality verification

## Outcome and environment

PB15 ran from `feature/pb15-system-verification`, created from clean `main`
at PB14 merge `392dc12`. No production/development warehouse migration, data,
checkpoint, or container volume was changed. A current-source test database
was provisioned under a distinct Compose project for destructive fixture
tests. Docker test databases remain available; they were not removed.

Observed environment: macOS 26.0 / Apple Silicon `arm64`; Python 3.12.12;
PySpark 4.0.3 / Py4J 0.10.9.9 with Temurin Java 21; Apache Airflow 3.2.2;
PostgreSQL 18.7 on `linux/arm64`; FastAPI runtime Python 3.12.12; frontend
tests/build in Node 24.15.0. PostgreSQL has no published host port. Nginx is
bound to `127.0.0.1:8088`; the API and database stay on the internal Docker
network.

The PB14 implementation had already been merged into `main`. PB15 required
no business-code changes. A separate browser verification script was added
to place current-system screenshots in Sprint 4 without overwriting PB14
evidence.

## System and data evidence

- The raw workbook SHA-256 matched the registered snapshot ID
  `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`;
  actual and manifest sizes both equal 45,622,278 bytes. The workbook was
  hashed but not parsed again.
- The staged partition manifest reconciles 1,067,371 source rows to
  1,067,371 dated rows and 0 invalid-date rows across 604 non-empty dates.
  The source calendar covers 739 daily windows, including empty windows.
- Active development warehouse (read-only check): PostgreSQL 18.7, 6,500
  committed facts, 6,500 distinct source row IDs, signed amount GBP
  115,936.6200, December 1–2, 2009. Two batches are COMMITTED; checkpoint
  remains at December 3, 2009, not exhausted.
- All 6,500 published rows have clear DQ11 status. Current facts include
  6,355 sales, 130 cancellation lines, 10 adjustment lines and 5 free/zero
  lines. 1,888 lines resolve to the approved unknown-customer key. Analytics
  and API totals reconcile to the PB10–PB14 evidence.
- Historical PB08/PB09 real-batch evidence remains bounded to December 1–2.
  PB08/PB09 and PB14 exact results are linked in the [traceability
  matrix](test-traceability.md); this PB15 run did not publish another
  historical day.

## Current-source tests

Successful runs are listed separately because their scopes overlap:

- PB04 source acquisition/conversion/profile fixtures: 2 passed.
- PB05 replay/window fixtures: 7 passed.
- PB06 PySpark transform fixtures: 10 passed.
- PB10 analytical contract unit tests: 6 passed.
- PB07 fresh PostgreSQL migration/catalog/constraints/persistence tests: 6
  passed. Migrations 001 and 002 were applied to isolated project
  `retailinsight-pb07-pb15` and repeat migration was recognized.
- PB08 publication fixture tests on an isolated PostgreSQL database: 2
  passed, covering artifact rejection, rollback, retry, duplicate publication,
  empty window and exhaustion.
- PB09 Airflow DAG/schedule/task policy test: 1 passed.
- PB10 live read-only warehouse integration tests: 8 passed.
- FastAPI suite in the running current-source API container: 26 passed.
- Frontend Vitest: 19 passed. Vue typecheck and Vite production build passed.
- Chrome browser script: passed with 0 normal-operation page/console errors;
  all 15 page/viewport combinations passed across five pages at 360, 390 and
  430 px.

The aggregate test count is not summed because regression scopes overlap.
An initial invocation of the complete unit discovery used the wrong Python
environment and was denied local Spark loopback binding; no individual suite
was counted from that failed run. The source/Arrow suites were rerun in the
PB02 environment and Spark in `.venv-pb06` with the required local socket
access; all passed. PB10's first integration invocation was sandbox-blocked
and reported one skip; rerun with local Docker access passed all eight tests.
These were execution-environment issues, not product defects.

## Performance and recovery

DOC-09 TN03 benchmarked a checksum-verified, deterministic 50,000-row sample
from 28 staged source partitions (2009-12-01 through 2010-01-11). After Spark
startup, input read/selection, PB06 transform, row reconciliation, and clean/
quarantine Parquet writes took **4.752 seconds**. It produced 50,000 accepted,
0 quarantined, 50,000 distinct accepted row IDs, 1,053 retained duplicate
candidates, and exact signed GBP 972,147.0400. The sample is a multi-date
throughput benchmark; it is not one production daily window and it was not
published to PostgreSQL. DOC-09's initial ≤300-second target is provisional
and requires team confirmation.

DOC-09 TN04 used 5 warmups for each of five filtered routes, then 100
sequential measured requests (20 per route) through Nginx to the current API.
All 125 responses returned HTTP 200. Measured p50 was **19.03 ms** and p95
**24.84 ms**, with no concurrency. Scope was 6,500 warehouse facts, 38
matching 85123A lines, and a Dec 1 inclusive / Dec 4 exclusive query range.
The preliminary ≤3-second p95 target is not a confirmed team SLO. This is a
local single-user sample, not a concurrency or distributed benchmark.

Previously measured actual December 2 Airflow execution was 16.106 s
end-to-end, 6.558 s Spark, 0.159 s staging and 0.245 s publication. These are
carried-forward actual PB09 measurements, not remeasured in PB15. The PB08
fixture backup/restore check was run in its isolated test project: restored
facts = 6, signed GBP 64.1234 and 3 batch rows, matching the fixture source.
Rollback/retry/checkpoint and lost-acknowledgement recovery remain covered by
the accepted PB08/PB09 evidence.

## Replay scope and limitations

DOC-07 PB15 and DOC-09 TC03 require successive historical windows, an empty
window, exhaustion, recovery and actual data evidence. DOC-09 §1.3 calls for
an actual source backfill in the execution order, but neither DOC-07 nor the
DOC-09 final release checklist explicitly says to replay all 739 calendar
windows. PB09 already has a scheduler-triggered demo fixture and one manual
real-data next-window run; test fixtures cover contiguous populated/empty/
exhausted windows. **Full replay of 739 windows (604 non-empty partitions)
remains unverified** and is recorded as a scope/acceptance question, not as a
passed release check. No full replay or development checkpoint advancement
was attempted in PB15.

See [test results](test-results.md), [quality findings](data-quality-report.md),
[performance results](performance-report.md), [defects](defect-register.md)
and [release readiness](release-readiness.md). PB15 has real evidence for all
bounded systems and test paths, but final readiness is **blocked pending
Product Owner direction on full-history replay and confirmation or approval
of remaining provisional/reproducibility NFR evidence**.

## Subsequent final verification

The initial results above retain their original scope. The Product Owner then
authorized a separate real-data replay and clean checkout verification. Direct
replay completed 179 of 739 windows and stopped at the durable May 29, 2010
checkpoint. All 216,258 input IDs reconciled to 216,257 facts and one
quarantine, with GBP 3,917,643.5710 signed accepted amount. TN07 passed the
clean checkout path on the existing Apple Silicon host. See the
[final verification record](final-release-verification.md) and
[current release gate](release-readiness.md).

## Final performance remediation

Removed unused daily monetary work from coverage calls and unused distinct
aggregates from chart calls. Disabled automatic server-side preparation
for the API pool after generic plan measurements reproduced expensive
repeated fact scans. No schema migration, data modification or caching was
required. Final p95 was 458.33 ms over the exact expanded benchmark.
All 125 responses returned HTTP 200, all 20 baseline JSON responses matched,
and direct warehouse queries verified both broad and filtered chart totals.
The isolated warehouse retained 179 committed batches and attempts, 216,257
facts and its May 29 checkpoint. Its fact ID and amount export matched the
previous audit byte for byte. The development warehouse retained 6,500
facts, GBP 115,936.6200 signed and its December 3 checkpoint.

Resume was assessed after the retest. The 560 remaining windows would take
about 79 minutes at the pilot rate before interruptions or workload growth.
The isolated volume and May 29 checkpoint are preserved for review. If
full replay is required, use the [repository procedure](resume-isolated-replay.md)
and repeat broad-range performance testing after completion. At the time of
that assessment, PB15 awaited review; this was superseded by the final
acceptance record below. [Performance report](performance-report.md)

## Final Product Owner decision

The Product Owner accepts the PB15 evidence and approves its bounded local
release scope. The approved results are 179 committed windows, 216,258
reconciled source rows, 216,257 accepted facts, one quarantine, and GBP
3,917,643.5710 accepted signed amount. TN03/TN04 target values are approved
by the Product Owner for local conditions. Observed results were 4.752
seconds for TN03, 5,375.07 ms TN04 baseline overall p95, and 458.33 ms
optimized overall p95, with all five endpoints under 3,000 ms.

At this stage of the record, team confirmation had not yet been supplied.
This historical status was superseded by the final Product Owner decision
below, which explicitly confirms team approval. No confirmation is inferred
from Product Owner approval alone.

## Final Product Owner acceptance

The Product Owner formally accepts PB15 for 8 SP. The Product Owner
explicitly confirms that all five Team 15 members approved TN03 and TN04.
This records the reported team decision without adding signatures, meeting
minutes or dates.

Accepted results remain 179 of 739 committed windows, 216,258 reconciled
source rows, 216,257 accepted facts, one quarantined record, and GBP
3,917,643.5710 accepted signed amount. TN03 measured 4.752 seconds after
Spark startup against the approved 300-second target. TN04 optimized overall
p95 measured 458.33 ms against the approved 3,000-ms local target, and all
five routes met the target. TN04 baseline overall p95 was 5,375.07 ms.

Sprint 4 accepted progress is 8/13 SP and overall core acceptance is 88/93
SP. PB16 remains pending at 5 SP. The 560-window deferral and all previously
recorded verification limitations remain in force.
