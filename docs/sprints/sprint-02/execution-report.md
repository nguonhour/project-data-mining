# Sprint 2 execution report

## Delivered increment

PB06 through PB09 were implemented and accepted by the Product Owner for 29
story points. The verified increment includes PySpark classification and
quarantine, the PostgreSQL warehouse and DQ11 merchandise eligibility,
transactional publication, and Airflow integration. Evidence links and
measured results are in the individual [PB06](pb06-execution.md),
[PB07](pb07-execution.md), [PB08](pb08-execution.md), and
[PB09](pb09-execution.md) records.

PB09's bounded historical run used Airflow 3.2.2, Python 3.12.12 and ARM64.
All eight DAG tasks succeeded for December 2, 2009: 3,277 input and published
rows, zero quarantined rows, GBP 62,763.5900 signed amount, and checkpoint
advancement to December 3. The successful scheduler-triggered demo and
failure/recovery checks are detailed in its evidence. Ten PB06 and two PB08
regression tests passed.

## Acceptance and limits

- Accepted: **29/29 Sprint 2 SP**; cumulative core project acceptance:
  **54/93 SP**.
- Configured but not observed: scheduler-triggered midnight daily execution.
- Not verified: replay across all 739 historical windows, full-history
  performance, distributed deployment, or controlled reprocessing.
- No additional historical batches were executed for this acceptance update.

Actual review and retrospective meetings, attendance, team feedback and
administrative closeout are not evidenced. See the [acceptance report](acceptance-report.md),
[sprint review](sprint-review.md), [retrospective record](retrospective.md),
and [closure report](closure-report.md).
