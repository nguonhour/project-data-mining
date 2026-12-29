# RetailInsight

RetailInsight is a proposed data engineering and analytics mini-project for historical retail transactions. The repository is initialized to support the approved design; pipeline, warehouse runtime, API, dashboard, and deployment services have not yet been implemented.

## Approved architecture

- Apache Airflow orchestrates historical batch windows.
- PySpark transforms staged data and writes attempt-specific accepted and quarantine artifacts.
- PostgreSQL stores batch control state and the dimensional warehouse.
- FastAPI serves validated analytical queries.
- Vue.js, TypeScript, and D3.js provide the browser dashboard.
- Nginx is the gateway; Docker Compose is the planned local deployment method.
- Scikit-learn forecasting is optional and follows the core release gate.

No live streaming, microservices, Kafka, Kubernetes, or Redis are part of the approved design. No functional service configuration is present yet.

## Repository map

- `airflow/dags/` — orchestration definitions (planned)
- `config/` — non-secret settings
- `data/raw/` — immutable source files; keep out of Git
- `data/staged/` — standardized historical partitions; generated
- `data/attempts/` — canonical batch-attempt artifacts, reports, and manifests
- `data/profiles/` — source profiling results
- `docs/plan/` — ten planning PDFs and the original schema SQL
- `docs/sprints/` — sprint planning and evidence records
- `infra/` — planned Docker, Nginx, and PostgreSQL configuration
- `pipeline/` — source, transform, load, monitoring, and common code boundaries
- `warehouse/migrations/` — reviewed SQL migrations; not executed by initialization
- `web/backend/`, `web/frontend/` — co-located application boundaries
- `tests/` — fixtures and future test layers

## Getting started

Review [the documentation index](docs/README.md) and the Sprint 1 planning files under `docs/sprints/sprint-01/`. Copy `.env.example` to `.env` only when local configuration is implemented; provide secrets outside version control. There is no runnable Compose stack or application entry point yet.

## Current status

Repository structure and documentation foundations are initialized. Dataset acquisition, source profiling, pipeline implementation, migration execution, service setup, and test execution remain pending. See the sprint records for planned work and evidence fields; no task is marked complete by this initialization.
