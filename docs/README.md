# RetailInsight documentation

## Approved planning set

[RetailInsight baseline V1.1](baseline/README.md) and the V1.2 management revisions record the approved scope, Team 15 membership, approval evidence and change control. The [document register](baseline/document-register.md) links to DOC-01 through DOC-10 and traces each document to related designs and evidence. The [DOC-05 SQL companion](plan/RetailInsight_DOC-05_PostgreSQL_Schema_V1.0.sql) retains its original version.

## Working records

- `sprints/sprint-01/` — planning, backlog, daily log, review, and retrospective templates. Sprint records distinguish planned, accepted, and review-ready work with evidence links.
- [Decisions and open risks](decisions/management-v1.2.md) — confirmed responsibilities, capacity, submission format and outstanding calendar dates.
- `evidence/` — links or copies of run and test artifacts when needed; PB02–PB04 evidence is recorded under `sprints/sprint-01/`.

## Artifact contract

Keep original datasets immutable under `data/raw/`; standardized historical partitions belong under `data/staged/`. Canonical pipeline outputs are scoped to a batch and attempt under `data/attempts/<batch_id>/<attempt_id>/` (accepted records, quarantine records, quality report, and output manifest). Profiling results belong under `data/profiles/`. Generated datasets and local secrets are excluded from Git.

## Sprint handoff

- [Sprint 1 closure preparation](sprints/sprint-01/closure-report.md) records 25/25 accepted points, pending ceremonies and schedule variance.
- [Sprint 2 planning](sprints/sprint-02/planning.md) records the approved backlog, assignments and fixture-first integration priority.
- [Sprint 2 acceptance](sprints/sprint-02/acceptance-report.md) records 29/29 accepted points; [closure status](sprints/sprint-02/closure-report.md) distinguishes implementation acceptance from unrecorded administrative meeting outcomes.
- [Sprint 3 backlog](sprints/sprint-03/backlog.md), [acceptance report](sprints/sprint-03/acceptance-report.md), [review](sprints/sprint-03/sprint-review.md), [retrospective](sprints/sprint-03/retrospective.md) and [closure status](sprints/sprint-03/closure-report.md) record all 26/26 points accepted and 80/93 overall core points accepted. Administrative closure is pending unrecorded ceremonies. [PB14 evidence](sprints/sprint-03/pb14-execution.md) includes corrected filtered chart reconciliation and actual desktop/mobile screenshots. [Sprint 4 readiness](sprints/sprint-04/readiness.md) covers the remaining 13 core points.
- [Sprint 4 records](sprints/sprint-04/pb15-execution.md) include test traceability, measured performance, defect register and release readiness. PB15 is accepted for 8 SP under the approved bounded local-release scope (Sprint 4 8/13 SP; overall core 88/93 SP). PB16 remains pending at 5 SP.
- [PB16 delivery package](release/final-report.md) includes the editable academic report and [PDF](release/RetailInsight_Final_Report.pdf), editable [presentation](release/RetailInsight_Presentation.pptx) and [PDF](release/RetailInsight_Presentation.pdf), [15-minute script](release/presentation-script.md), [live demo guide](release/live-demo-guide.md), [rehearsal checklist](release/rehearsal-checklist.md), [final release checklist](release/final-release-checklist.md) and [PB16 execution evidence](sprints/sprint-04/pb16-execution.md). PB16 is prepared for review, not accepted; its expanded-warehouse dashboard credential gate and rehearsal remain unresolved.
