# PB02 — Development environment verification

**Verification date:** 2026-12-29  
**Host:** Apple Silicon MacBook Pro, macOS 26.6.2, `arm64`  
**Repository:** branch `main`; initial status clean at `a387c5e` before PB02 edits. No commit or push was performed.

## Installed tool versions

| Tool | Observed version/result |
| --- | --- |
| Python default | 3.14.3 (`/opt/homebrew/bin/python3`) |
| Python selected for project | 3.12.12 (`python3.12`, arm64) |
| Java | OpenJDK Temurin 21, build `21+35-LTS` |
| Git | 2.50.1 (Apple Git-155) |
| Docker CLI / daemon | 29.10.2; daemon OS `Docker Desktop`, architecture `aarch64` |
| Docker Compose | v5.8.1 |
| Node.js | v25.6.1 |
| npm | 11.9.0 |
| pandas in `.venv` | 2.3.3 |
| openpyxl in `.venv` | 3.1.5 |
| PostgreSQL host installation | Not checked as an installed service; no local PostgreSQL service was initialized |

## Compatibility assessment

| Planned technology | Finding for this host and Python 3.12 |
| --- | --- |
| Apache Airflow | Python 3.12 is in the supported range in the current Airflow prerequisites. PostgreSQL 18 is a suitable planned metadata DB version in the documented tested range. Airflow itself was not installed. |
| PySpark | Current Spark docs support Python 3.11+ and Java 17/21/25. Installed Python 3.12 and Java 21 meet those requirements. PySpark was not installed. |
| PostgreSQL | PostgreSQL 18 is currently supported upstream and is within Airflow's documented PostgreSQL compatibility range. No database/container service was started. |
| FastAPI | Current docs/examples target Python 3.10+; Python 3.12 is compatible. FastAPI was not installed. |
| Vue.js | Current quick-start requires Node `^22.18.0 || >=24.12.0`; Node 25.6.1 satisfies that range. Vue/npm dependencies were not initialized. |
| scikit-learn | Current installation docs require Python 3.10+ for the 1.7 line; Python 3.12 is compatible. Forecasting is optional and scikit-learn was not installed. |
| Docker on Apple Silicon | Docker daemon reported `aarch64`. `docker run --rm --platform linux/arm64 alpine:3.21 uname -m` completed and returned `aarch64`. |

Compatibility references (official): [Airflow prerequisites](https://airflow.apache.org/docs/apache-airflow/stable/installation/prerequisites.html), [PySpark installation](https://spark.apache.org/docs/latest/api/python/getting_started/install.html), [PostgreSQL version policy](https://www.postgresql.org/support/versioning/), [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/), [Vue quick start](https://vuejs.org/guide/quick-start.html), [scikit-learn installation](https://scikit-learn.org/stable/install), and [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/).

## Commands executed and actual results

- `uname -m` → `arm64`; `sw_vers` → macOS 26.6.2.
- `python3 --version`, `python3.12 --version`, `java -version`, `git --version`, `docker --version`, `docker compose version`, `node --version`, `npm --version` → versions listed above.
- `git branch --show-current`, `git status --short --branch` → `main`, initially clean and tracking `origin/main`.
- `python3.12 -m venv .venv` → created project-specific environment.
- `.venv/bin/python -m pip install pandas==2.3.3 openpyxl==3.1.5` → successfully installed pandas, openpyxl, and resolved dependencies.
- `.venv/bin/python -c 'import platform, pandas, openpyxl; ...'` → imports succeeded; Python 3.12.12 arm64, pandas 2.3.3, openpyxl 3.1.5.
- `.venv/bin/python -m pip check` → `No broken requirements found.`
- `.venv/bin/python -m pip freeze > requirements.txt` → recorded exact installed Python dependency versions.
- `git check-ignore --no-index -v ...` with representative paths → confirmed `.venv`, `.env`, raw/staged/attempt/profile/clean/quarantine data, `node_modules`, and build outputs are ignored.
- `docker info --format 'Server={{.ServerVersion}} OS={{.OperatingSystem}} Arch={{.Architecture}}'` → Docker Desktop daemon 29.10.2, `aarch64`.
- `docker run --rm --platform linux/arm64 alpine:3.21 uname -m` → `aarch64`; temporary container exited successfully.

No dataset was downloaded. No project services, frontend/backend dependencies, or ML dependencies were installed. No tests, migration, commit, or push were run.

## PB02 acceptance status

**Accepted for the local development foundation.** Python 3.12 venv setup is repeatable, pinned dependencies install/import correctly, setup instructions are in the root README, ignore rules were checked, and the Docker daemon ran an ARM64 container. Full stack services remain future work; this evidence does not claim those services are installed or integrated.

## Next step

Proceed to PB03 by acquiring the workbook from the DOC-02 source citation only after confirming the source/license, then save it immutably under `data/raw/<snapshot>/` and record its SHA-256, size, worksheet names, headers, and source URL. Do not replace measured profile facts with planned values.
