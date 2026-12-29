# Sprint 2 daily logs

Record each actual working date, completed work and linked evidence, current work, blockers and next steps. Record any change in forecast or availability against the [approved calendar](../../baseline/project-calendar.md). The planned sprint dates are tracked separately from actual execution.

## 2026-12-29

- **Completed:** Verified the clean `main` branch includes the PB05 merge (`cd95620`); created `feature/pb06-pyspark-transformation`. Reviewed DOC-02, DOC-04, DOC-05, DOC-06 and DOC-09. Added the first PB06 transformer, fixture tests, isolated runtime pin, and README setup guidance.
- **Completed:** Installed PySpark 4.0.3 / Py4J 0.10.9.9 in `.venv-pb06`; nine fixture tests passed. Ran populated 2009-12-01 and empty 2009-12-12 windows, both with reconciliation and attempt-scoped artifacts. Verified the populated row-ID set and warehouse-compatible core types.
- **Evidence:** [PB06 execution record](pb06-execution.md).
- **Next step:** Product Owner reviews PB06 evidence. PostgreSQL publication, Airflow orchestration, and durable checkpoint changes remain in PB08/PB09 scope. No warehouse publication or checkpoint change occurred.

## PB06 acceptance follow-up — 2026-12-29

- **Completed:** Added rule version `pb06-v1.1.0`, DQ11 review-candidate quarantine, separate `invalid_date` partition execution, and source-manifest DQ12 reconciliation. Nine fixture tests passed.
- **Measured:** 2009-12-01 had 3,223 rows = 2,577 accepted + 646 quarantined DQ11 candidates (358 distinct codes). Snapshot partitions reconciled to 1,067,371 source rows with zero invalid-date rows. The invalid-date path and 2009-12-12 empty date each executed with zero rows.
- **Evidence:** [PB06 execution record](pb06-execution.md) and [Sprint 2 acceptance criteria](acceptance-criteria.md).
- **Status:** PB06 criteria met on `feature/pb06-acceptance-review`; follow-up merge to `main` is pending. PB07 cannot branch from clean main until that merge.

## PB06 DQ11 correction — 2026-12-29

- Replaced the digits-only quarantine rule with the PB04 review flag for codes containing whitespace or symbols. Ten fixtures passed, including acceptance of valid alphanumeric codes and quarantine for an independent validation error.
- Replayed December 1, 2009 under `pb06-v1.2.0`. All 3,223 source IDs reconciled to 3,223 accepted and zero quarantined, with zero DQ11 candidates and a signed total of GBP 53,173.0300. The run took 6.779 s. [PB06 execution evidence](pb06-execution.md)
- Final Product Owner acceptance and the follow-up merge are pending.

## PB06 formal acceptance — 2026-12-29

- The Product Owner formally accepted `pb06-v1.2.0` and credited PB06 with 8 story points. [Acceptance record](acceptance-criteria.md)
- Sprint 2 reached 8 of 29 accepted story points. With 25 accepted in Sprint 1, overall core progress reached 33 of 93.
- The acceptance branch awaits commit and merge.

## PB07 warehouse — 2026-12-29

- Branched from the PB06 acceptance merge at `9b5b987`. Started PostgreSQL
  18.7 on native ARM64. Ran the approved migration on a disposable database
  and then initialized development with 739 historical dates.
- Six integration tests passed, including schema constraints, view fixtures,
  persistence and a six-row PB06 staging comparison. The comparison matched
  PostgreSQL-generated amounts to Parquet by row ID. [Execution evidence](pb07-execution.md)
- PB07 awaits Product Owner review. Accepted Sprint 2 progress is still 8 of 29.

## PB07 DQ11 correction — 2026-12-29

- Applied migration 002 on a fresh database and upgraded the existing
  development database from 001. Repeat setup recognized both versions.
- Six integration tests passed. The fixture retained all seven signed lines
  for reconciliation at GBP 44.7468 and returned eligible merchandise net
  GBP 20.2468. Final PB07 acceptance is pending.
  [Execution evidence](pb07-execution.md)

## PB07 formal acceptance

- The Product Owner accepted PB07 for 5 story points, including the DQ11
  correction in migration 002. [Acceptance record](acceptance-criteria.md)
- Accepted progress reached 13 of 29 Sprint 2 points and 38 of 93 core project
  points. The PB07 branch awaits commit and merge.

## PB08 publication — 2026-12-29

- Started from the PB07 acceptance merge at `ec1814a`. Both warehouse
  migrations applied to the isolated PB08 database.
- The two integration test methods passed. The fixture demonstrated rollback,
  a new attempt retry, DQ11 eligibility, an out-of-order rejection, and an
  empty contiguous window.
- Published only December 1, 2009. Staging and facts each matched all 3,223
  expected rows and GBP 53,173.0300 signed. The checkpoint reached December 2
  and stayed there on duplicate publication. [PB08 execution evidence](pb08-execution.md)
- PB08 awaits Product Owner review. Accepted progress remains 13 of 29 Sprint
  2 points and 38 of 93 core project points.

## PB08 formal acceptance

- The Product Owner formally accepted PB08 for 8 story points. The decision
  covers the verified historical batch, exact reconciliation, duplicate
  prevention, rollback, retry, and checkpoint behavior.
  [Execution evidence](pb08-execution.md)
- Accepted progress reached 21 of 29 Sprint 2 points and 46 of 93 core
  project points. The PB08 branch awaits commit and merge.

## PB09 Airflow integration — 2026-12-29

- Branched from PB08 merge `0979f21`. Verified isolated Airflow 3.2.2,
  the T01–T08 DAG, both schedule configurations and warehouse integration.
- Manual Airflow published December 2 with 3,277 accepted rows, zero
  quarantined and GBP 62,763.5900 signed. The warehouse checkpoint advanced
  to December 3.
- The scheduler triggered one demo fixture and the DAG was paused after it.
  Separate fixtures verified rollback, retries, lost acknowledgement, a
  contiguous empty day and exhaustion. [PB09 execution evidence](pb09-execution.md)
- PB09 awaits Product Owner review. Accepted Sprint 2 progress remains
  21 of 29 points.

## PB09 acceptance and Sprint 2 closure preparation — 2026-12-29

- The Product Owner accepted PB09 for 8 SP based on the recorded Airflow,
  warehouse, recovery and regression evidence. The midnight daily schedule was
  configured but not observed. Full-history replay and distributed deployment
  remain unverified. [PB09 execution evidence](pb09-execution.md)
- Sprint 2 implementation acceptance is 29/29 SP. Overall core acceptance is
  54/93 SP. The sprint review and retrospective meeting details remain
  unprovided; this record does not claim attendance, discussion or a meeting
  outcome. [Acceptance report](acceptance-report.md)
- Prepared a Sprint 3 readiness checklist against approved DOC-07 PB10–PB14
  (26 SP). No Sprint 3 implementation started. [Sprint 3 readiness](../sprint-03/readiness.md)
