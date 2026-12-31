# RetailInsight

RetailInsight is a data engineering and analytics mini-project for historical retail transactions. PB01–PB15 are accepted (88/93 core story points). The local historical batch pipeline, PostgreSQL warehouse, FastAPI service and Vue/D3 analytics dashboard are implemented. PB16 final delivery artifacts are prepared for Product Owner review; PB16 acceptance and Sprint 4 closure remain pending.

## Project baseline

Retail Sales Analytics and Demand Forecasting Using a Data Warehouse and Automated ETL Pipeline is a Team 15 project for Data Engineering and Management at ITC, GIC, with lecturer NGIN Kimlong. See the [V1.1 project baseline](docs/baseline/README.md) for the approved planning documents, accepted V1.2 management revision and V1.3 closure records for review. Team 15 plans four one-week sprints with 25 person-hours per week. Sprint 1 implementation is accepted (25 of 25 points). The [internal calendar](docs/baseline/project-calendar.md) targets January 2, 2027. The lecturer submission date and [Sprint 1 administrative closure](docs/sprints/sprint-01/closure-report.md) are pending.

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

- `airflow/dags/` — PB09 historical replay orchestration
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

The verified host is an Apple Silicon Mac (`arm64`) running macOS 26.6.2. Use Python 3.12; the exact project interpreter is recorded in `.python-version`. The dataset acquisition, Parquet conversion, and profiling dependencies and their resolved versions are pinned in `requirements.txt`.

From the repository root:

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'import pandas, openpyxl, pyarrow; print(pandas.__version__, openpyxl.__version__, pyarrow.__version__)'

# For the registered snapshot, conversion and profiling can be rerun safely:
python pipeline/source/convert_workbook.py --workbook data/raw/<snapshot_id>/online_retail_II.xlsx
python pipeline/source/profile_parquet.py --conversion-manifest data/staged/<snapshot_id>/conversion_manifest.json
```

The verified versions are Python 3.12.12, pandas 2.3.3, openpyxl 3.1.5, and PyArrow 27.0.0. `.venv/` and `.env` are ignored by Git. Do not put credentials in tracked files.

Docker Engine and Compose are available through the local Docker Desktop daemon. On this host the daemon reported Docker 29.10.2 and `aarch64`; an ARM64 Alpine container returned `aarch64`. To repeat that container check:

```bash
docker info --format 'Server={{.ServerVersion}} OS={{.OperatingSystem}} Arch={{.Architecture}}'
docker run --rm --platform linux/arm64 alpine:3.21 uname -m
```

For the registered workbook, `pipeline/source/convert_workbook.py` writes immutable snapshot-scoped Parquet artifacts and `pipeline/source/profile_parquet.py` profiles those artifacts without rescanning Excel. The detailed PB04 evidence is in `docs/sprints/sprint-01/pb04-dataset-profiling.md`.

The PB07 Compose configuration starts a standalone PostgreSQL warehouse. See
[the PB02 environment evidence](docs/sprints/sprint-01/pb02-environment-verification.md)
for the original compatibility observations.

## Historical replay simulation (PB05)

From the repository root, use your registered snapshot and the project virtual environment. The partitioner verifies the conversion manifest and reuses a verified partition set. Simulation run IDs identify a single invocation. Use a new ID to retry a failed window.

```bash
snapshot=bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980
stage="data/staged/$snapshot"
.venv/bin/python -m pipeline.replay.partition_events "$stage/conversion_manifest.json"
manifest="$stage/event_partitions/partition_manifest.json"
state="data/attempts/$snapshot/replay-local.sqlite"
.venv/bin/python -m pipeline.replay.simulate "$manifest" --state "$state" step --run-id local-001
.venv/bin/python -m pipeline.replay.simulate "$manifest" --state "$state" status
```

Use a fresh local state file to start from the first historical day. To simulate a failure on the next window, run `step` with a fresh `--run-id` and `--fail "fixture failure"`, then retry with another run ID. A local checkpoint stores simulation progress only. See the [PB05 results](docs/sprints/sprint-01/pb05-batch-replay.md) and [planned Airflow cadence](config/replay_schedule.json).

## PySpark transformation (PB06)

PB06 uses an isolated Python 3.12 environment with Apache PySpark 4.0.3 and
Java 21. Set up the pinned runtime and execute the fixture checks with:

```bash
python3.12 -m venv .venv-pb06
.venv-pb06/bin/python -m pip install -r requirements-pb06.txt
.venv-pb06/bin/python -m unittest discover -s tests/unit -p 'test_pb06_transform.py'
```

Transform a populated historical partition or a verified empty date:

```bash
.venv-pb06/bin/python -m pipeline.transform.pb06_transform 2009-12-01
.venv-pb06/bin/python -m pipeline.transform.pb06_transform 2009-12-12 --require-empty
.venv-pb06/bin/python -m pipeline.transform.pb06_transform invalid_date --require-empty
```

Each run creates `clean.parquet`, `quarantine.parquet`, `dq_report.json`, and
`output_manifest.json` under `data/attempts/<batch_id>/<attempt_id>/`. Attempt
outputs are generated and excluded from Git. PB06 does not publish to PostgreSQL
or advance a durable checkpoint. See [PB06 execution evidence](docs/sprints/sprint-02/pb06-execution.md).

## PostgreSQL warehouse (PB07)

Create local database credentials, then start PostgreSQL 18.7, apply the
approved DOC-05 migration and DQ11 correction, and seed the historical calendar. The Compose
environment uses a named volume and has no published host port.
[Setup and integration tests](infra/postgres/README.md) ·
[PB07 execution evidence](docs/sprints/sprint-02/pb07-execution.md)

## Transactional publication (PB08)

Publish one verified PB06 daily attempt into an isolated PostgreSQL warehouse.
The loader checks artifact integrity and row lineage, reconciles staging to
facts, and commits publication with the replay checkpoint.
[Setup and publication instructions](infra/postgres/README.md#publish-one-verified-daily-attempt-pb08) ·
[PB08 execution evidence](docs/sprints/sprint-02/pb08-execution.md)

## Airflow integration (PB09)

The Airflow DAG runs the approved T01–T08 flow and selects historical event
dates from the PostgreSQL checkpoint. Airflow metadata is isolated from
the warehouse, and Spark runs in its own Python environment.
[Setup, scheduling and recovery](airflow/README.md) ·
[PB09 execution evidence](docs/sprints/sprint-02/pb09-execution.md)

## Dataset attribution

The project uses UCI's [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), DOI [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), under CC BY 4.0. The source manifest records its checksum, attribution, license and actual workbook metadata. The original workbook and generated Parquet/attempt artifacts are excluded from Git; provide the registered workbook locally before rerunning acquisition or conversion.

## Application and regression tests

The PostgreSQL service is started and migrated with the [warehouse instructions](infra/postgres/README.md). The read-only API and same-origin Vue dashboard run through the [backend/Nginx setup](infra/backend/README.md); Swagger is at `http://localhost:8088/docs` and the dashboard is at `http://localhost:8088/`. Do not expose PostgreSQL or put credentials in tracked files.

Run frontend checks with the pinned Node 24.15.0 container from the repository root:

```bash
docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm ci
docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm test
docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm run build
```

Run the backend/API suite in the running API container as documented in
[`infra/backend/README.md`](infra/backend/README.md#tests). Other fixture and
integration suites are listed in their [Sprint 4 test traceability matrix](docs/sprints/sprint-04/test-traceability.md).
The accepted PB15 figures cover the documented bounded datasets and local
conditions; they are not full-history, cold-start, concurrent or distributed
claims.

## Current status

The Product Owner has accepted PB04 conversion and profiling, PB05 local
replay, and PB06 rule version `pb06-v1.2.0`, which is merged into `main`.
The Product Owner has accepted PB07, including the DQ11 correction in
migration 002.
The Product Owner has accepted PB08 based on the verified December 1, 2009
publication and recovery fixtures.
The Product Owner has accepted PB09 for 8 points. Sprint 2 implementation
acceptance is 29/29 points; cumulative core project acceptance is 54/93.
The daily midnight schedule is configured but has not been observed triggering
a run. Full-history replay and distributed deployment remain unverified. The
Sprint 2 acceptance and administrative status are summarized in the
[acceptance report](docs/sprints/sprint-02/acceptance-report.md) and
[closure report](docs/sprints/sprint-02/closure-report.md). The Product Owner
has accepted PB10–PB14. Sprint 3 accepted progress is 26/26 and overall core
acceptance was 80/93 entering Sprint 4. PB15 is formally accepted for 8 SP;
current core acceptance is 88/93 and Sprint 4 acceptance is 8/13. PB15
verified 179 historical windows in isolation and a fresh checkout on the
existing Mac. The expanded warehouse API sample measured 458.33 ms p95 after
remediation against the approved 3-second target. The remaining 560 windows,
independent machine verification, cold-start/concurrent/full-history
performance and normal midnight scheduling remain unverified. PB16 (5 SP)
remains pending. Optional machine learning remains outside core scope. See the
[Sprint 3 backlog](docs/sprints/sprint-03/backlog.md) and
[PB10 evidence](docs/sprints/sprint-03/pb10-execution.md),
[PB12 evidence](docs/sprints/sprint-03/pb12-execution.md), and
[Sprint 4 readiness](docs/sprints/sprint-04/readiness.md).
[PB11 backend setup](infra/backend/README.md) starts the local read-only API;
open Swagger UI at `http://localhost:8088/docs`.
[Documentation index](docs/README.md)

## Final delivery package (PB16)

The [final academic report source](docs/release/final-report.md) and [PDF](docs/release/RetailInsight_Final_Report.pdf), editable [PowerPoint deck](docs/release/RetailInsight_Presentation.pptx) and [presentation PDF](docs/release/RetailInsight_Presentation.pdf), [speaker script](docs/release/presentation-script.md), [live-demo guide](docs/release/live-demo-guide.md), [rehearsal checklist](docs/release/rehearsal-checklist.md), and [release checklist](docs/release/final-release-checklist.md) are prepared. See [PB16 execution evidence](docs/sprints/sprint-04/pb16-execution.md).

**Demo scope:** the available live application on port 8088 is connected to the 6,500-fact development warehouse. The separate preserved PB15 volume is now reachable through the read-only PB16 gateway at port 8089, and its API totals reconcile to 216,257 facts. The browser walkthrough and new expanded-data screenshots remain pending; do not present port 8088 as the expanded warehouse. PB16 is pending Product Owner review (Sprint 4 8/13 SP; overall core 88/93 SP). The official lecturer submission deadline and team rehearsal remain unconfirmed/pending.

Confirmed Team 15 members, student IDs, roles, capacity and the current
planning baseline are in the [team register](docs/baseline/team-register.md)
and [management baseline](docs/baseline/project-baseline.md).
