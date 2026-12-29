# Sprint 2 acceptance criteria

| PBI | DOC-07 acceptance evidence |
| --- | --- |
| PB06 | Verify fixture classifications and quarantine reasons for sales, cancellations, adjustments/free-zero and invalid values. Show exact decimal amounts and input = accepted + quarantined for the batch. Preserve lineage and stable IDs. |
| PB07 | Execute the existing migration on a fresh PostgreSQL test database. Inspect keys, constraints, four dimensions, unknown members and fact joins. |
| PB08 | Stage and verify artifacts, publish one batch, then rerun it. Prove exact row-ID set and signed-sum agreement, no duplicate facts, and rollback with checkpoint unchanged on pre-commit failure. |
| PB09 | Run the planned Airflow T01–T08 path with a successful fixture and an actual batch if source and quality gates are ready. Record run and attempt logs, inject a failure, verify the checkpoint stays fixed and show safe recovery. |

Tie observations to DOC-04, DOC-05 and DOC-09. Record the run, fixture or snapshot, expected and observed results, and review status for each criterion.
