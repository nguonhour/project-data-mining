# PB15 analytical query performance

**Status:** Accepted by the Product Owner for the bounded local-release scope.

The Product Owner confirms that all five Team 15 members approved TN03
(50,000 verified rows within 300 seconds after Spark startup) and TN04
(local HTTP API p95 no greater than 3,000 ms under documented benchmark
conditions). This records the explicit confirmation supplied by the Product
Owner; it does not invent individual signatures, dates or meeting minutes.
Measured TN03 was 4.752 seconds. TN04 optimized overall p95 was 458.33 ms,
and all five analytical routes met the target. The 5,375.07 ms baseline is
preserved in the performance evidence.

The approved release scope is 179/739 historical windows: 216,258 unique
source records, 216,257 accepted facts, one quarantine, GBP 3,917,643.5710
accepted signed amount, and checkpoint May 29, 2010. The remaining 560
windows are deferred. Full-history, cold-start, concurrent and distributed
performance and normal midnight scheduler execution remain unverified.

The 216,257-fact TN04 baseline exceeded the 3-second target. Execution
plans showed that API coverage requests computed unused sales amounts
through the daily view, and chart requests computed unused distinct counts.
Coverage now reads the same committed control records without joining the
daily view. Charts use a dedicated aggregation for exact gross, cancellation
and net amounts. The existing PB10 contracts still support consumers that
need daily distinct counts or warehouse-wide daily amounts.

Tail latency persisted in the first HTTP retest. Forcing PostgreSQL generic
prepared plans reproduced multi-second executions and 4,165 repeated
fact index scans for the broad unfiltered scope. The API pool disables
automatic server-side preparation while retaining bound parameters and
read-only transactions. PostgreSQL can choose a plan from the actual date,
product and country parameters. This adds per-execution planning work.
The existing indexes and current autoanalyzed statistics supported fast
custom plans, so this change requires no schema migration, new index,
cache or publication change.

[Performance evidence](../sprints/sprint-04/performance-report.md) ·
[Release readiness](../sprints/sprint-04/release-readiness.md)
