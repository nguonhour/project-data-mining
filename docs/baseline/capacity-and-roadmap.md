# Capacity and four-week roadmap

Team 15 has five members. Each plans five hours per week for four one-week sprints, giving **25 person-hours per week** and **100 person-hours for the project**. This is planned availability. See the [approved internal calendar](project-calendar.md). The lecturer submission date remains pending.

| Relative week | Sprint goal | Core points | Optional points | Planned team hours |
| --- | --- | ---: | ---: | ---: |
| 1 | Establish the source and environment, verify profiling, and demonstrate historical replay selection | 25 | 0 | 25 |
| 2 | Implement PySpark ETL, reconciled PostgreSQL publication and safe retries | 29 | 0 | 25 |
| 3 | Verify analytical SQL, FastAPI and dashboard KPI/filter behavior | 26 | 0 | 25 |
| 4 | Run integration checks, finish the report and slides, and rehearse the live demonstration | 13 | 13 | 25 |
| **Total** | | **93** | **13** | **100** |

Feasibility remains unverified. Story points express relative effort and uncertainty. Use estimated task hours, including ceremonies, integration, testing and review, to check each sprint against available hours. Check progress and revise the forecast at each sprint review. Sprint 1 implementation acceptance reached 25 points. Administrative closure is pending, and this count is not a velocity estimate.

Sprints 2 and 3 concentrate the most core points. Warehouse publication and reconciliation are dependencies for the dashboard, and delays there can consume the final integration and rehearsal window. Prioritize a small end-to-end core path and its acceptance evidence. Keep UI polish secondary to verified KPIs and recovery. Start optional forecasting only after core acceptance and a capacity check. Submit any proposed scope change through [change control](change-control.md).
