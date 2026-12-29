# Sprint 2 integration testing plan

1. Verify a labeled fixture against DOC-09 for positive sales, cancellations, zero price, invalid fields and duplicate candidates. Check exact signed-decimal totals and counts before warehouse use.
2. Run the existing migration on an isolated fresh PostgreSQL database. Inspect constraints, dimensions, unknown members and joins.
3. Stage accepted Parquet records and compare manifest, staging and committed facts by counts, row-ID set and signed sums. Repeat publication to prove idempotency.
4. Inject a controlled pre-commit failure and verify that facts and checkpoint remain consistent. Retry the same logical batch with a new attempt ID and verify one successful publication.
5. Execute Airflow on the fixture through the planned task sequence and capture run IDs, status, metrics and errors. Use a real source window only after reviewed quality rules and fixture verification.
6. Record pass, fail, blocked or deferred status and evidence per check. Keep fixture results identifiable, and retain generated data and credentials outside Git.

## PB08 verification and recovery

The [PB08 fixture and execution evidence](pb08-execution.md) covers steps 3
and 4. Run the fixture in a disposable Compose project. Inject failure
after the transaction has issued the checkpoint update but before commit,
then read the durable checkpoint from another connection. Confirm the failed
attempt is logged and retry with a new verified attempt artifact for the
same window. Process the next empty fixture window in order to verify
zero-row publication without skipping dates.

The [operator procedure](../../../infra/postgres/README.md) documents the
manifest pin and safe duplicate invocation.

## PB09 orchestration evidence

Step 5 was verified with a manual Airflow run for the next real window
and exactly one scheduler-triggered demo fixture run. Isolated fixtures
covered the transformation gate, transactional rollback, new attempt,
lost acknowledgement, empty day and exhaustion.
[PB09 execution evidence](pb09-execution.md) ·
[Airflow recovery instructions](../../../airflow/README.md)
