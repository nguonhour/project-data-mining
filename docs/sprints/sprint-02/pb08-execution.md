# PB08 transactional warehouse publication

## Scope and runtime

On 2026-12-29, work started from clean main at `ec1814a`, the PB07 acceptance
merge. DOC-04 §§5–6, DOC-05 §5, DOC-09’s warehouse tests, and the accepted
[PB07 DQ11 decision](../../decisions/pb07-dq11-merchandise-metrics.md) guided the
implementation. The isolated `retailinsight-pb08` warehouse ran PostgreSQL 18.7
on ARM64 with migrations 001 and 002 applied. Both approved migration files
were reused unchanged. The loader uses the existing Python 3.12/PyArrow
environment and the Compose `psql` wrapper.

## Execution contract

`pipeline/load/artifacts.py` validates the supplied expected manifest digest,
PB03 snapshot identity and verified metadata, the PB05 partition manifest and
selected Parquet checksums, and PB05’s deterministic daily batch ID. It checks
the attempt UUID, rule version, declared and actual counts, exact source row
IDs and lineage, the clean and quarantine schemas, decimal amounts, and DQ
report consistency. It reads only the selected Parquet partition and attempt
outputs. The expected manifest digest is an operator-provided integrity pin.

The loader registers the actual source metadata and creates a checkpoint at
the first historical day if absent. A single PostgreSQL transaction locks the
checkpoint and batch, validates ownership and the next contiguous window,
and uses COPY into a temporary relation before inserting accepted staging rows.
It resolves dimensions and inserts facts, omitting both generated amount fields.
It verifies row identity, values, counts and exact signed sums in staging and
facts, then checks DQ11 status and visibility via the migration 002 views.
The attempt and batch commit with the checkpoint. A conflicting artifact or
fact raises an error. Resubmitting the identical committed manifest returns
`already_committed`. Failure logging uses a separate transaction after
rollback and never replaces a committed or reserved attempt.

## December 1, 2009 measured results

| Item | Observed |
| --- | --- |
| Snapshot | `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980` |
| Batch / attempt | `7219634dfbd662224fb724663cffa925aa79141b10ec030ba61b9b9075776408` / `233c3da9-90df-4e1a-8825-620a0f132132` |
| Output manifest SHA-256 | `4ce9c9cbff47cf99b3b0480d404380b239fab0215fbe546123a53410603ba50d` |
| Registration | UCI Online Retail II workbook, 45,622,278 bytes, acquired at 2026-12-29T06:56:37.636391+00:00. Registered range 2009-12-01 inclusive through 2011-12-10 exclusive. |
| Row counts | 3,223 input, 3,223 accepted, 0 quarantined, 3,223 staging rows and 3,223 facts |
| Exact reconciliation | Independent comparison matched all row IDs, amounts, record classes, sheet/physical row lineage and exact DQ reasons across artifact, staging and facts |
| Signed financial total | GBP 53,173.0300 in each layer |
| Record classes | 3,105 sales at GBP 54,513.5000, 110 cancellations at GBP −1,340.4700, 7 adjustments at GBP 0.0000 and 1 free/zero at GBP 0.0000 |
| Dimension rows | 1 date, 1,345 products, 118 customers and 9 countries. Customer and country totals include the unknown members. 916 facts used customer key 0 and 0 used country key 0. |
| DQ11 | 3,223 clear, 0 unresolved and 0 unknown. The flagged and unknown cases were verified separately in the fixture. |
| Daily merchandise view | GBP 54,513.5000 gross, GBP 1,340.4700 cancellation amount, GBP 53,173.0300 net, 119 orders, 91 identified customers and 39 cancellation invoices. An independent Parquet calculation matched all six results. |
| Control state | One `COMMITTED` batch, one `COMMITTED` attempt, no active attempt. Checkpoint advanced from 2009-12-01 to 2009-12-02 and remains unexhausted. |
| Duplicate invocation | `already_committed`, with the same checkpoint, 3,223 facts, one batch and one attempt |
| Timings | Validation 0.021 s and publication 0.274 s. Duplicate validation 0.020 s and duplicate transaction 0.112 s. Transaction timings include the local Compose/psql invocation and exclude validation and source initialization. |

## Automated integration evidence

Two test methods passed in 2.242 seconds on a fresh isolated database with
both migrations. The first invocation exposed a case mismatch in one
exception assertion. The transactional test passed in that invocation and
both methods passed after the assertion was corrected.

- Artifact rejection covers a wrong manifest digest, modified Parquet bytes,
  mismatched snapshot, window, attempt, rule version and accepted count.
- The three-day fixture rejects the last window while the checkpoint still
  expects the first. An injected failure immediately before commit rolls back
  staged records, dimensions, facts, successful states and checkpoint update.
  A separate transaction records the failed attempt. Reusing its ID is
  rejected, and a new verified attempt for the same day succeeds.
- The fixture commits 5 accepted of 6 input rows and records 1 quarantine.
  The quarantined line has an invalid quantity and an independent DQ11 flag.
  Its staging and fact rows retain GBP 61.1234 signed in full. A flagged sale
  and a sale with unknown review status remain in the reconciliation view
  and are excluded from merchandise totals. The merchandise view reports
  GBP 20.2468 gross, GBP 5.1234 cancellations and GBP 15.1234 net. The fixture
  checks known and unknown dimension keys, generated amounts, exact lineage
  and identities, DQ11 reasons, identical replay and conflicting artifact
  rejection.
- The immediately following empty day commits zero rows and advances the
  checkpoint to the third day. The final day commits one row and marks the
  fixture exhausted. Final fixture state is 6 facts, GBP 64.1234 signed and
  three committed attempts plus one failed attempt.

## Review and limits

The Product Owner formally accepted PB08 for 8 story points based on the
historical publication, exact reconciliation, duplicate prevention, rollback,
retry, and checkpoint evidence. Accepted progress is 21 of 29
Sprint 2 points and 46 of 93 core project points. This is the local operator
path with one daily partition held in memory. It supports ordinary contiguous
publication for the accepted PB06 v1.2.0 rule. Airflow scheduling, approved
historical reprocessing, full-volume performance and backfill remain later
work. The historical checkpoint stands at December 2. No later historical
window was published.
