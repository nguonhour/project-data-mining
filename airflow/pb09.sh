#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export AIRFLOW_HOME="${AIRFLOW_HOME:-$PWD/data/attempts/airflow/pb09}"
export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=True
export AIRFLOW__CORE__EXECUTOR=LocalExecutor
export AIRFLOW__CORE__PARALLELISM=2
export AIRFLOW__CORE__EXECUTION_API_SERVER_URL="http://127.0.0.1:${PB09_API_PORT:-8799}/execution/"
export AIRFLOW__API__HOST=127.0.0.1
export AIRFLOW__API__PORT="${PB09_API_PORT:-8799}"
export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS=pb09:admin
export AIRFLOW__SCHEDULER__ENABLE_HEALTH_CHECK=True
export AIRFLOW__SCHEDULER__SCHEDULER_HEALTH_CHECK_SERVER_HOST=127.0.0.1
export AIRFLOW__SCHEDULER__SCHEDULER_HEALTH_CHECK_SERVER_PORT="${PB09_HEALTH_PORT:-8979}"
export AIRFLOW__DAG_PROCESSOR__MIN_FILE_PROCESS_INTERVAL=10
export AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL=10
export AIRFLOW__CORE__DEFAULT_TIMEZONE=utc
export PB07_PROJECT="${PB07_PROJECT:-retailinsight-pb08}"
export SPARK_LOCAL_IP="${SPARK_LOCAL_IP:-127.0.0.1}"
umask 077
mkdir -p "$AIRFLOW_HOME"
.venv-pb09/bin/python - <<'PY'
import json
import os
from pathlib import Path
import secrets

root = Path(os.environ["AIRFLOW_HOME"])
for name, content in (
    ("api-jwt-secret", secrets.token_hex(32)),
    ("simple_auth_manager_passwords.json.generated", json.dumps({"pb09": secrets.token_urlsafe(32)})),
):
    try:
        with (root / name).open("x") as output:
            output.write(content)
    except FileExistsError:
        pass
PY
export AIRFLOW__API_AUTH__JWT_SECRET
AIRFLOW__API_AUTH__JWT_SECRET="$(cat "$AIRFLOW_HOME/api-jwt-secret")"
if [[ "${1:-}" == serve ]]; then
    pids=()
    trap 'if (( ${#pids[@]} )); then kill "${pids[@]}" 2>/dev/null || true; wait || true; fi' EXIT
    trap 'exit 130' INT TERM
    for component in api-server scheduler dag-processor; do
        args=("$component")
        if [[ "$component" == scheduler ]]; then args+=(--skip-serve-logs); fi
        .venv-pb09/bin/airflow "${args[@]}" >> "$AIRFLOW_HOME/$component.log" 2>&1 &
        pids+=("$!")
    done
    while true; do
        for pid in "${pids[@]}"; do
            kill -0 "$pid" 2>/dev/null || exit 1
        done
        sleep 2
    done
fi
exec .venv-pb09/bin/airflow "$@"
