# Sprint 2 integration testing plan

1. Verify a labeled fixture against DOC-09 for positive sales, cancellations, zero price, invalid fields and duplicate candidates. Check exact signed-decimal totals and counts before warehouse use.
2. Run the existing migration on an isolated fresh PostgreSQL database. Inspect constraints, dimensions, unknown members and joins.
3. Stage accepted Parquet records and compare manifest, staging and committed facts by counts, row-ID set and signed sums. Repeat publication to prove idempotency.
4. Inject a controlled pre-commit failure and verify that facts and checkpoint remain consistent. Retry the same logical batch with a new attempt ID and verify one successful publication.
5. Execute Airflow on the fixture through the planned task sequence and capture run IDs, status, metrics and errors. Use a real source window only after reviewed quality rules and fixture verification.
6. Record pass, fail, blocked or deferred status and evidence per check. Keep fixture results identifiable, and retain generated data and credentials outside Git.
