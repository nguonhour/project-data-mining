"""Historical RetailInsight replay. Schedule time never selects the event date."""

import json
import os
from pathlib import Path
import subprocess

from airflow.sdk import dag, get_current_context
from airflow.providers.standard.operators.python import PythonOperator
import pendulum

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "config/replay_schedule.json").read_text())
MODE = os.environ.get("PB09_MODE", "daily")
if MODE not in {"daily", "demo"}:
    raise ValueError("PB09_MODE must be daily or demo")
TASK_IDS = (
    "select_batch", "reserve_batch", "validate_input", "spark_transform",
    "verify_outputs", "stage_warehouse", "publish_batch", "report_run",
)


def execute_step(step):
    context = get_current_context()
    run = context["dag_run"]
    args = [str(ROOT / ".venv/bin/python"), "-m", "pipeline.orchestration.replay",
            step, run.run_id, "--fault", (run.conf or {}).get("fault", "none")]
    if step == "report_run" and context["ti"].xcom_pull(task_ids="publish_batch") is not None:
        args.append("--confirmed")
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=False)
    if result.stderr:
        print(result.stderr, flush=True)
    if result.returncode:
        raise RuntimeError(f"Replay task {step} failed")
    value = json.loads(result.stdout)
    print(json.dumps(value), flush=True)
    return value


@dag(
    dag_id="retailinsight_replay",
    start_date=pendulum.datetime(2026, 1, 1, tz=CONFIG["scheduler_timezone"]),
    schedule=CONFIG[f"{MODE}_cron"],
    catchup=CONFIG["catchup"],
    max_active_runs=CONFIG["max_active_runs"],
    is_paused_upon_creation=True,
    default_args={
        "retries": CONFIG["retries"],
        "retry_delay": pendulum.duration(seconds=CONFIG["initial_retry_delay_seconds"]),
        "retry_exponential_backoff": CONFIG["retry_exponential_backoff"],
    },
    tags=["retailinsight", MODE],
)
def replay():
    previous = None
    for step in TASK_IDS:
        current = PythonOperator(
            task_id=step, python_callable=execute_step, op_kwargs={"step": step},
            trigger_rule="all_done" if step == "report_run" else "all_success",
        )
        if previous is not None:
            previous >> current
        previous = current


retailinsight_replay = replay()
