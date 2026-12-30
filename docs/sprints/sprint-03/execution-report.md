# Sprint 3 execution report

## Outcome

The approved Sprint 3 backlog (PB10–PB14, 26 SP) is implemented and accepted
by the Product Owner: PB10 5 SP, PB11 5 SP, PB12 8 SP, PB13 3 SP and PB14 5
SP. Accepted Sprint 3 progress is **26/26 SP**. Overall core project
acceptance is **80/93 SP**. PB15 (8 SP) and PB16 (5 SP) remain.

## Evidence summary

- PB10 analytical query contracts and fixture/direct-fact verification:
  [PB10 evidence](pb10-execution.md).
- PB11 FastAPI and Vue/D3 overview, PostgreSQL integration, tests, build and
  browser checks: [PB11 evidence](pb11-execution.md).
- PB12 trend/product/country analytics and desktop/mobile verification:
  [PB12 evidence](pb12-execution.md).
- PB13 cancellation analytics: [PB13 evidence](pb13-execution.md).
- PB14 shared filters, reset/validation/empty behavior, filtered chart/KPI
  correction, direct PostgreSQL reconciliation, 26 backend tests, 19 frontend
  tests, production build and 15 mobile page/viewport checks:
  [PB14 evidence](pb14-execution.md).

## Limitations carried into Sprint 4

The application is verified against bounded published warehouse dates, not
the full historical dataset. Full-history replay and system-scale performance
are unverified. The 15.605 ms PB10 warm-cache SQL observation is not an API p95
benchmark; an API p95 result has not been established. PB09 midnight daily
scheduling was configured but not observed. The official lecturer deadline
remains unconfirmed. These items should be handled only within approved PB15
and PB16 scope and recorded with actual evidence.

## Ceremony record

This execution report records implementation and Product Owner acceptance.
It does not assert a Sprint Review or Retrospective meeting occurred; no date,
attendance, meeting notes or team feedback were supplied.
