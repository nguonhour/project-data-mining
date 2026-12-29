# RetailInsight project baseline V1.1

**Official title**  
Retail Sales Analytics and Demand Forecasting Using a Data Warehouse and Automated ETL Pipeline

**Academic context**  
Institute of Technology of Cambodia (ITC), GIC. Data Engineering and Management, lecturer NGIN Kimlong, [Team 15](team-register.md).

| Baseline area | Approved scope and controlling documents |
| --- | --- |
| Charter and scope | Use historical UCI Online Retail II transactions to demonstrate automated batch ETL, a dimensional warehouse and an interactive sales dashboard. Forecasting is optional and follows core acceptance. DOC-01 and DOC-02. |
| Requirements | DOC-03 controls 32 functional requirements (27 core, five optional) and ten non-functional requirements. DOC-09 maps these to planned tests and DQ01–DQ12. |
| Data and pipeline | DOC-02 and DOC-04 specify immutable source snapshots, provenance and deterministic row identity, historical windows, Airflow orchestration, PySpark transforms, attempt artifacts and reconciliation before publication. |
| Warehouse | DOC-05 specifies PostgreSQL control, staging and analytical schemas, one accepted transaction line per fact, date/product/customer/country dimensions and atomic publication with checkpoint advancement. The companion SQL and migration are identical. |
| Application and deployment | DOC-06 specifies FastAPI, a Vue.js/TypeScript/D3.js dashboard, Nginx gateway and local Docker Compose deployment. Analytical reads use committed warehouse data. |
| Delivery | DOC-07 retains the four-sprint roadmap, 19 backlog items and 106 estimated story points (93 core, 13 optional). Four one-week sprints at 25 person-hours per sprint provide 100 planned person-hours. See the [roadmap](capacity-and-roadmap.md) and [team responsibilities](team-register.md). |
| Forecast and final delivery | DOC-08 controls chronological evaluation of optional forecasting. DOC-09 controls evidence and release quality checks. DOC-10 controls the final report and presentation framework. |

The accepted planning baseline is V1.1. See the [document register](document-register.md) for the V1.2 management revisions and [approval register](approval-register.md) for their status.

The submission consists of the GitHub repository, PDF report, presentation slides and a live demonstration. The 15-minute presentation includes the live demonstration. The calendar start and submission dates remain unconfirmed.

PB02, PB03 and PB04 are accepted, totaling 18 of 25 Sprint 1 points (72%). PB01 remains open for deadline confirmation. PB05 is pending.
