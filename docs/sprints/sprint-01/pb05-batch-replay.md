# PB05 historical batch replay evidence

**Status** — Accepted by the Product Owner, 5 SP. Decision recorded on 2026-12-29 in the [acceptance report](acceptance-report.md).

The branch `feature/pb05-batch-replay` started from clean `main` at `f1bc760`, the merge of the V1.1 baseline and V1.2 management documents. PB02–PB04 are accepted. PB01 is accepted under the revised internal calendar criterion. The lecturer submission date remains external to replay.

## Implementation and contract

- DOC-04 governs event-date staging, the daily window and attempt behavior. DOC-05 governs batch control and future warehouse checkpoint publication. DOC-07 PB05 and DOC-09 TC03–TC04 govern replay evidence.
- The partitioner reads PB04's conversion manifest and verifies Parquet size, SHA-256 and footer row counts. It streams 8,192-row batches and publishes a complete partition directory from temporary staging. A repeat run validates the original and generated artifacts before reuse. The workbook was neither downloaded nor opened for this work.
- The dated layout is `data/staged/<snapshot>/event_partitions/event_date=YYYY-MM-DD/`. The `event_partitions` directory lets the entire partition set be published together and keeps PB04's sheet files at their existing paths. Null canonical timestamps go in the sibling `invalid_date/` exception partition when present. The manifest records the exception reason and the original cells remain in `source_values_json`.
- A batch covers a source-calendar day from inclusive midnight to exclusive next midnight. Event timestamps remain timezone-naive as in PB04. Batch ID is SHA-256 of the compact UTF-8 JSON array `[snapshot_id, window_start, window_end]`, with endpoints formatted as ISO 8601 timestamps to seconds.
- SQLite persists local reservations, run IDs, attempt UUIDs, expected row counts, status, timestamps, errors and the simulated checkpoint. A failed attempt leaves the checkpoint unchanged. A new run ID retries the same batch with a new UUID. Repeating a run ID or finishing an already finished attempt is a no-op. A second run cannot reserve while an attempt is active. An operator may mark a confirmed abandoned attempt failed.
- Successful simulations advance one day, including empty windows with zero expected rows. Once exhausted, selection returns exhaustion without creating an attempt. In Sprint 2, only a successful PostgreSQL warehouse publication transaction may advance the durable checkpoint.

## Actual data and replay results

| Measure | Observed |
| --- | ---: |
| Source snapshot | `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980` |
| First window start | 2009-12-01 00:00:00 inclusive |
| Final window end | 2011-12-10 00:00:00 exclusive |
| Daily windows | 739 |
| Populated date partitions | 604 |
| Empty windows | 135 |
| Invalid-date rows and partitions | 0 rows, 0 partitions |
| Dated source rows | 1,067,371 |
| Source reconciliation | 1,067,371 dated + 0 invalid = 1,067,371 expected |
| Parquet files and bytes | 674 files, 79,243,067 bytes |

A separate verification streamed only row IDs and timestamps and used a temporary SQLite index. Each of the 1,067,371 unique source row IDs appeared exactly once in output and every timestamp belonged to its output date.

The full local simulation recorded 739 successful windows and one injected failure, with 740 attempts in total. The first window had 3,223 rows and batch ID `7219634dfbd662224fb724663cffa925aa79141b10ec030ba61b9b9075776408`. The injected failure left the checkpoint at December 1. The retry used the same batch ID and a different UUID, then advanced the checkpoint to December 2. A duplicate invocation was a no-op and selection returned exhaustion on reaching December 10.

| Local measurement | Elapsed |
| --- | ---: |
| Partition build including manifest and integrity work | 1.321 s |
| Verified partition reuse | 0.229 s |
| Separate row ID and date verification | 5.110 s |
| Full local metadata-only replay simulation | 0.834 s |

These are observed runs on the local development host. The replay time covers checkpoint and attempt simulation using manifest counts.

## Scheduling and test evidence

[Planned scheduler configuration](../../../config/replay_schedule.json) defines daily midnight UTC and a one-minute demonstration cadence. Both select the next historical event day. Use a single mode at a time, with catchup disabled, one active run and two planned retries with exponential backoff starting at one minute. Airflow execution, DAG logging and transactional publication tests remain pending. The local simulator exercises window and checkpoint semantics for TC03–TC04.

`.venv/bin/python -m unittest discover -s tests/unit -v` passed all nine tests, including seven PB05 checks for boundaries, identity, empty and invalid inputs, retries, duplicate execution, reservation recovery, exhaustion and row preservation. The partition check also confirms verified reuse and rejects a modified output file.

The partition sets and local simulation state remain under Git-ignored data paths. No PB05 code writes warehouse tables or changes the SQL migration.
