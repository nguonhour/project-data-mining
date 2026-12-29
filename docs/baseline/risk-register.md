# Current risks and external dependencies

| Risk or dependency | Impact | Owner and response |
| --- | --- | --- |
| Lecturer submission deadline unconfirmed | Submission and presentation logistics remain uncertain. | Heng Nguonhour confirms the official date and records the response. |
| Sprint 1 implementation acceptance recorded 17 calendar days after planned end | Sprint 2 and 3 goals are past their planned windows. Sprint 4 is in progress in the baseline calendar. | Hong Dyhengmesa and the team confirm remaining availability and estimate the [small integration slice](../sprints/sprint-02/planning.md). |
| Remaining time may be insufficient for core scope | Airflow, PySpark, PostgreSQL, API, dashboard, verification and final artifacts compete for time. | Heng Nguonhour prioritizes verified core evidence, confirms recovery decisions and routes any change through [change control](change-control.md). |
| Unresolved cleaning rules or transactional failure | Data may not reconcile or recovery could leave inconsistent checkpoint state. | Bun Sengleang and Hong Dyhengmesa start with labeled fixtures, exact row-ID and decimal reconciliation, and rollback/retry checks. |
| Scrum ceremonies pending | Administrative Sprint 1 closure remains open. | Hong Dyhengmesa schedules and records the actual Sprint Review and Retrospective. |
