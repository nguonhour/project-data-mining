# Sprint 2 risks

| Risk | Response |
| --- | --- |
| Planned window elapsed and remaining capacity unconfirmed | Verify individual hours and estimate the first end-to-end fixture slice. See [variance](../sprint-01/schedule-variance.md). |
| Toolchain integration or migration failure | Check compatible local images and a fresh test database early. |
| Ambiguous classification | Review PB04 findings and freeze a rule version for real-data use. Start with controlled fixtures. |
| Partial publication, duplicates or lost checkpoint | Exercise exact reconciliation, transactional rollback, stable batch identity and retry with a new attempt. |
| Schedule pressure displaces release evidence | Focus on one verified core path and keep optional ML and large replay outside the initial slice. |
