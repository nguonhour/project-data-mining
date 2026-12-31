# Sprint 4 implementation readiness

Sprint 4 is the final approved core sprint. The DOC-07 scope supplied for
implementation readiness is **13 SP**: PB15 System testing and quality
verification (8 SP), then PB16 Final report, presentation and demonstration
(5 SP). Together with the accepted 80/93 core points, acceptance of these two
items would complete the 93-point core backlog. Do not add optional ML to this
core total.

## PB15 — System testing and quality verification (8 SP)

Readiness actions:

- Review DOC-09 test and release criteria before deriving the execution
  matrix; retain the approved KPI, DQ11 and lineage definitions.
- Test the current-source end-to-end path across API, frontend and existing
  PostgreSQL data, including supported filters, empty/partial/unprocessed
  coverage and failure behavior.
- Record actual system performance measurements with dataset size, hardware,
  warm/cold conditions and concurrency. Do not use the PB10 15.605 ms warm
  SQL observation as an API p95 or system-performance result.
- Decide and document whether the approved release criteria require a
  bounded replay or full 739-window replay. Current full-history replay and
  full-history performance are unverified; do not infer success from the two
  previously published dates.
- Confirm PB09 scheduler evidence accurately: the daily midnight UTC schedule
  was configured but not observed; a demo scheduler-triggered run was
  observed. Do not claim an unobserved daily schedule.
- Run the approved regression, integration, data-quality, security and
  recovery checks and retain actual results and limitations.

Known verification gaps entering PB15:

- Full-history replay and full-volume performance have not been verified.
- An API p95 benchmark has not been established.
- The midnight daily schedule has not been observed triggering.
- Distributed deployment is unverified.
- Do not change accepted warehouse schema, source data, checkpoint state or
  transformation policy without a separately approved discrepancy/change.

## PB16 — Final report, presentation and demonstration (5 SP)

Readiness actions:

- Assemble the final report from accepted planning baseline, implementation
  evidence, limitations and PB15 results; do not turn unverified items into
  claims.
- Prepare presentation slides and a reproducible live demonstration of the
  working application and data path. The approved presentation duration is
  15 minutes.
- Rehearse using the actual available local environment and retain a
  verified fallback if a live dependency fails.
- Confirm the official lecturer submission date and final submission package
  when available. The official deadline remains unconfirmed; the internal
  calendar target is not a substitute.

## Entry controls

- Start from clean main after Product Owner review and merge of the PB14
  acceptance branch.
- Preserve PostgreSQL volumes, warehouse facts, migrations and checkpoints.
- Reuse the accepted API, dashboard and evidence. Avoid unnecessary
  historical dataset scans.
- Keep optional forecasting/ML separate from PB15/PB16 core scope and only
  consider it after the 93-point core release gate and available-capacity
  review.
- Assign owners, calendar dates and review responsibilities during actual
  Sprint 4 planning; none are fabricated in this checklist.

## PB15 verification status

Current execution evidence and the acceptance gate are recorded in the
[PB15 report](pb15-execution.md), [traceability matrix](test-traceability.md),
[test results](test-results.md), [data quality report](data-quality-report.md),
[performance report](performance-report.md), [defect register](defect-register.md)
and [release checklist](release-readiness.md). PB15 is accepted for 8 SP
under the approved bounded local-release scope. The Product Owner explicitly
confirms that all five Team 15 members approved TN03/TN04 target values.
Sprint 4 progress is 8/13 and overall core progress is 88/93. PB16 materials
are prepared for Product Owner review and remain pending at 5 SP. The live
expanded-warehouse UI requires a valid local read-only credential; see
[PB16 execution](pb16-execution.md). Rehearsal remains pending.

The subsequent [final verification](final-release-verification.md) completed
179 isolated historical windows and passed the TN07 fresh checkout on the
existing Mac. The [release checklist](release-readiness.md) records current
decision items and supersedes the initial status above.
