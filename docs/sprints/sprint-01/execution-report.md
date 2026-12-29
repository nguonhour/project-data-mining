# Sprint 1 execution report

The approved Sprint 1 objective was to establish project initiation, a reproducible development environment, verified source acquisition and profiling, and a foundation for historical replay. The planned window was 2026-12-06 to 2026-12-12. Available execution evidence is dated 2026-12-29.

- PB01 established the accepted baseline, confirmed responsibilities and the internal calendar. See [PB01 review](pb01-baseline-review.md).
- PB02 verified Python 3.12 dependencies and Docker ARM64 execution. PB03 registered the UCI workbook with SHA-256, sheet headers and row counts. See [PB02](pb02-environment-verification.md) and [PB03](pb03-dataset-acquisition.md).
- PB04 converted both sheets to canonical Parquet and profiled 1,067,371 records. Source values and provenance were preserved. See [PB04](pb04-dataset-profiling.md).
- PB05 verified 739 daily windows, 604 populated partitions, 135 empty days, zero invalid-date rows and 1,067,371 reconciled rows. It verified unique stable row IDs, deterministic batch IDs, unique attempt IDs, failure/retry, duplicate execution and exhaustion. See [PB05](pb05-batch-replay.md).
- The existing unit suite was rerun on 2026-12-29. All nine tests passed, including seven PB05 checks.

Airflow scheduling, PySpark transformation, PostgreSQL publication and transactional checkpoint advancement remain Sprint 2 work. Sprint 1 replay evidence is from a local simulation.
