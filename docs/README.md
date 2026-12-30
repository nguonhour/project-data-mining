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
- [Sprint 3 backlog](sprints/sprint-03/backlog.md) preserves approved PB10–PB14 (26 points), with 18 points accepted for PB10, PB11 and PB12. Overall core acceptance is 72/93 SP. [PB11 evidence](sprints/sprint-03/pb11-execution.md) records the accepted FastAPI backend and Vue/D3 overview. [PB12 evidence](sprints/sprint-03/pb12-execution.md) records formal acceptance of F19–F21, including desktop verification and all 12 mobile checks. PB13 and PB14 remain pending.
