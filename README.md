# RetailInsight

RetailInsight is a data engineering and analytics mini-project for historical retail transactions. This repository contains the approved project structure and an initialized local Python environment for Sprint 1 dataset acquisition and profiling. The full pipeline, warehouse runtime, API, dashboard, and deployment services are not implemented yet.

## Approved architecture

- Apache Airflow orchestrates historical batch windows.
- PySpark transforms staged data and writes attempt-specific accepted and quarantine artifacts.
- PostgreSQL stores batch control state and the dimensional warehouse.
- FastAPI serves validated analytical queries.
- Vue.js, TypeScript, and D3.js provide the browser dashboard.
- Nginx is the gateway; Docker Compose is the planned local deployment method.
- Scikit-learn forecasting is optional and follows the core release gate.

No live streaming, microservices, Kafka, Kubernetes, or Redis are part of the approved design.

## Repository map

- `airflow/dags/` — orchestration definitions (planned)
- `config/` — non-secret settings
- `data/raw/` — immutable source files; excluded from Git
- `data/staged/` — standardized historical partitions; generated and excluded from Git
- `data/attempts/` — canonical batch-attempt artifacts, reports, and manifests; excluded from Git
- `data/profiles/` — source profiling results; excluded from Git
- `docs/plan/` — ten planning PDFs and the original schema SQL
- `docs/sprints/` — sprint planning and evidence records
- `infra/` — planned Docker, Nginx, and PostgreSQL configuration
- `pipeline/` — source, transform, load, monitoring, and common code boundaries
- `warehouse/migrations/` — reviewed SQL migrations; not executed by initialization
- `web/backend/`, `web/frontend/` — co-located application boundaries
- `tests/` — fixtures and future test layers

## Development environment

The verified host is an Apple Silicon Mac (`arm64`) running macOS 26.6.2. Use Python 3.12; the exact project interpreter is recorded in `.python-version`. The direct dataset-acquisition dependencies and their resolved versions are pinned in `requirements.txt`.

From the repository root:

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'import pandas, openpyxl; print(pandas.__version__, openpyxl.__version__)'
```

The verified versions are Python 3.12.12, pandas 2.3.3, and openpyxl 3.1.5. `.venv/` and `.env` are ignored by Git. Do not put credentials in tracked files.

Docker Engine and Compose are available through the local Docker Desktop daemon. On this host the daemon reported Docker 29.10.2 and `aarch64`; an ARM64 Alpine container returned `aarch64`. To repeat that container check:

```bash
docker info --format 'Server={{.ServerVersion}} OS={{.OperatingSystem}} Arch={{.Architecture}}'
docker run --rm --platform linux/arm64 alpine:3.21 uname -m
```

The repository does not yet include a runnable Compose stack. No PostgreSQL service, Airflow, PySpark, FastAPI, Vue application, or scikit-learn application has been installed or initialized. Check [the PB02 environment evidence](docs/sprints/sprint-01/pb02-environment-verification.md) for the compatibility findings and exact observations.

## Current status

The local Python environment supports initial dataset acquisition and profiling. Dataset acquisition, source profiling, pipeline implementation, migration execution, service setup, and test execution remain pending. Review [the documentation index](docs/README.md) and Sprint 1 records under `docs/sprints/sprint-01/`.
