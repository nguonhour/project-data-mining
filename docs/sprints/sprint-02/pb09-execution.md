# PB09 Airflow pipeline integration

**Product Owner status: Accepted for 8 story points.** The acceptance is based
on the bounded historical, scheduler-triggered demo, recovery and regression
evidence below. This status does not expand the measured scope: midnight daily
scheduling was configured but not observed; full-history replay and distributed
deployment remain unverified.

PB09 began on clean main at `0979f21`, the PB08 acceptance merge. The
implementation follows DOC-04 §3 (T01–T08), DOC-06 orchestration, DOC-07 PB09
(F29–F32 and F03–F04), and DOC-09 recovery checks. It reuses the verified
partition and replay identity from PB05, PB06 v1.2.0, the PB07 warehouse
and DQ11 views, and PB08 validation and publication.

## Runtime and deployment

- Apple Silicon `arm64`, Python 3.12.12, Apache Airflow 3.2.2, Standard provider
  1.13.1, LocalExecutor and local SQLite 3.51.2 metadata. `pip check` passed,
  metadata connection succeeded, and local DAG import errors were empty.
- Spark ran separately on PySpark 4.0.3, Py4J 0.10.9.9, and Temurin 21+35.
  The PostgreSQL 18.7 ARM64 warehouse remained in Compose with migrations 001
  and 002. The wrapper uses the database container's TCP connection without
  publishing a host database port.
- The API health response reported metadata, scheduler and DAG processor
  healthy. Services bind their operator endpoints to loopback. The launcher
  stores local authentication material in the ignored Airflow home. An
  auto-generated demo UI password appeared in a diagnostic log read and was
  rotated. The launcher now creates the credential file privately before
  startup and disables the extra worker log listener.
- One DAG, `retailinsight_replay`, selects either midnight UTC
  (`0 0 * * *`) or demo (`* * * * *`). Catchup is disabled, maximum active
  runs is one, and two retries use an initial 60-second exponential backoff.

## Manual historical execution

A manual `airflow dags test` ran all eight tasks successfully on try 1.
The initial CLI invocation used a relative DAG path and failed before the
run started. The absolute bundle path worked. The development warehouse
checkpoint was December 2, 2009, so only that next historical day ran.
The Airflow logical date was in 2026 and did not affect event-date selection.

| Field | Observed |
| --- | --- |
| Run ID | `manual__2026-12-29T11:02:11.880264+00:00` |
| Historical window | 2009-12-02 inclusive to 2009-12-03 exclusive |
| Batch / attempt | `284be38f0dfab8e8975b52af0f507d43994f62b38155db440a471b501b803925` / `ec81823a-2820-4aef-a95b-5815227bcb76` |
| Output manifest SHA-256 | `488af73d692a3613a0c771269b0ecd6e82868a1500cfbc376554ecfae0b920f7` |
| Row counts | 3,277 input, 3,277 accepted, 0 quarantined, 3,277 staged and 3,277 facts |
| Reconciliation | Independent comparison matched exact IDs, source lineage, amounts, classifications and DQ reasons between Parquet, staging and facts. All 3,277 had clear DQ11 status. |
| Signed total and KPIs | GBP 62,763.5900 signed; GBP 63,352.5100 gross; GBP 588.9200 cancellation amount; GBP 62,763.5900 net; 115 orders, 94 identified customers and 13 cancellation invoices |
| Control | COMMITTED batch and attempt. The checkpoint advanced from 2009-12-02 to 2009-12-03. Development has 6,500 facts across December 1 and 2, GBP 115,936.6200 signed. |
| Timings | 16.106 s DAG runtime, 6.558 s Spark, 0.159 s staging transaction and 0.245 s publication transaction |

## Scheduler and bounded fixtures

The demo scheduler created exactly one scheduled run
(`scheduled__2026-12-29T11:10:00+00:00`) in the isolated
`retailinsight-pb09-test-demo` warehouse. All eight tasks succeeded on try 1
in 17.998 s. The January 1, 2012 fixture published 3 of 4 inputs,
quarantined 1, and reconciled GBP 22.2468 signed. One accepted DQ11 flag
remained in reconciliation. The checkpoint advanced to January 2. The DAG
was paused after success and the persisted pause status was checked.

Three subsequent manual fixture runs, with demo scheduling still paused,
published January 2 (empty, zero staged/facts, 14.013 s), published January 3
(1 accepted fact, GBP 1.5000, 15.248 s), and reported exhaustion without
publishing (7.960 s). The final fixture checkpoint was January 4 with
`exhausted=true`.

## Verification

The DAG check passed both schedule configurations and verified the exact task
dependencies, retry policy and terminal reporting rule. The original PB06
fixture suite passed all 10 tests (7.637 s), and the PB08 combined publication
regression passed both tests (2.189 s). This confirmed that the added PB06
partition/attempt parameters and the shared staging step preserve the prior
standalone workflow. The two warehouse migrations remain unchanged.

The recovery fixture finished successfully in 216.075 s, including Airflow
retry waits. T07 try 1 failed immediately before commit and left the
checkpoint at 2012-01-01. PostgreSQL retained the failed attempt
`4f44902d-dcec-4903-9d95-745fee6fc411` with zero staging rows remaining.
Try 2 reused batch
`e1b34d69987b7e61804eb71a3a327eeecc8ad8347d1e2ca78631b154c196b673`,
regenerated its output under attempt `a4f6b5f3-17fc-42a8-88e0-009d9a06e480`,
and committed. The injected loss of acknowledgement put T07 back into
retry. Try 3 recognized the committed attempt and completed without
publishing the next day. PostgreSQL had one failed and one committed
attempt, 3 distinct facts totaling GBP 22.2468, and checkpoint 2012-01-02.

A separate fixture injected a failure at the Spark task boundary before
starting Spark. T04 failed after three tries, T05–T07 were marked upstream
failed, and T08 logged the failure and left the DAG failed. The failure
journal retained the assigned day. PostgreSQL still had zero facts and
zero attempts, and its checkpoint remained at 2012-01-01.

See the [Airflow operator and recovery instructions](../../../airflow/README.md).
This local deployment is designed for one host and one scheduler per
warehouse. The on-disk journal and run ownership marker must be retained for
recovery. The daily cron configuration was verified by import and the daily
mode was exercised manually. Only the every-minute demo cron was observed
triggering a scheduler run. Distributed deployment, a complete 739-window
backfill and full-history performance remain unverified.
