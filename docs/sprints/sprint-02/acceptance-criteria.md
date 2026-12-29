# Sprint 2 acceptance criteria

| PBI | DOC-07 acceptance evidence |
| --- | --- |
| PB06 | **Accepted by the Product Owner on 2026-12-29 for `pb06-v1.2.0` (8 story points).** Ten fixtures passed, including alphanumeric code retention and review flags independent of quarantine. December 1 reconciled 3,223 input to 3,223 accepted and zero quarantined with exact row IDs, intact lineage and GBP 53,173.0300 signed amount. Snapshot reconciliation and decimal precision passed. Earlier invalid-date execution evidence is retained. [PB06 execution evidence](pb06-execution.md) |
| PB07 | **Accepted by the Product Owner for 5 story points, including migration 002.** The correction aligns the merchandise views with DOC-04 DQ11 while preserving full reconciliation. Clean installation, upgrade from 001, repeat setup and six integration tests passed. [PB07 execution evidence](pb07-execution.md) |
| PB08 | **Accepted by the Product Owner for 8 story points.** Published December 1, verified 3,223 exact staging and fact IDs and GBP 53,173.0300 signed, and repeated the same artifact without duplicating facts. A pre-commit fixture failure preserved the checkpoint and a new attempt succeeded. An out-of-order fixture was rejected and the next contiguous empty day committed. [PB08 execution evidence](pb08-execution.md) |
| PB09 | Run the planned Airflow T01–T08 path with a successful fixture and an actual batch if source and quality gates are ready. Record run and attempt logs, inject a failure, verify the checkpoint stays fixed and show safe recovery. |

Tie observations to DOC-04, DOC-05 and DOC-09. Record the run, fixture or snapshot, expected and observed results, and review status for each criterion.
