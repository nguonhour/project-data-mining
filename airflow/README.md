# PB09 local Airflow replay

Airflow 3.2.2 runs in its own Python 3.12 virtual environment on the Apple
Silicon development host. The Python 3.12 constraints pin transitive
dependencies and `requirements-pb09.txt` pins the providers. Airflow uses
`.venv` for Arrow and warehouse calls and starts Spark in `.venv-pb06` with
Java 21. Neither the Airflow environment nor its SQLite metadata is shared
with the Spark or warehouse runtimes.
[Apache Airflow installation guidance](https://airflow.apache.org/docs/apache-airflow/3.2.2/start/index.html)

## Start and check the runtime

From the repository root, prepare the environments in the root README and
make sure the chosen warehouse has migrations 001 and 002 plus an active,
initialized source snapshot. The PB08 PostgreSQL connection stays inside the
Compose container. Airflow calls the existing Compose wrapper. The host
processes share the same local source, staged and attempt directories. Keep
the Airflow metadata, generated credentials, attempt outputs, and logs
under the ignored `data/attempts/` tree.

```bash
python3.12 -m venv .venv-pb09
.venv-pb09/bin/python -m pip install -r requirements-pb09.txt
.venv-pb09/bin/python -m pip check

export PB07_PROJECT=retailinsight-pb08
export PB09_MODE=daily
bash airflow/pb09.sh db migrate
bash airflow/pb09.sh db check
bash airflow/pb09.sh dags list-import-errors --local
```

To run one manual historical window, keep the scheduler stopped and use
Airflow's local DAG test command. This command executes the full pipeline
and can commit a window. Check the warehouse checkpoint first.

```bash
bash infra/postgres/db.sh sql -Atqc 'SELECT next_window_start, exhausted FROM retail_control.replay_checkpoint'
bash airflow/pb09.sh dags test retailinsight_replay -f "$PWD/airflow/dags/retailinsight_replay.py"
```

For scheduled runs, use `bash airflow/pb09.sh serve` in a dedicated
terminal. It starts the API server, scheduler and DAG processor.
The API listens on `127.0.0.1:8799` and the scheduler health listener on
`127.0.0.1:8979` by default. Check
`curl -fsS http://127.0.0.1:8799/api/v2/monitor/health` and review the metadata,
scheduler and DAG processor statuses. The local UI account is `pb09`.
Its password and API signing secret are generated under `AIRFLOW_HOME`.
The local logs are in that directory. Stop the stack with Ctrl+C.
The launcher skips the separate worker log server.

The DAG starts paused. Unpause it only when ready to advance the chosen
warehouse. Use `bash airflow/pb09.sh dags pause retailinsight_replay` to
stop scheduling. Use a single mode and Airflow metadata home for the running
warehouse. To change modes, pause the DAG, finish its active run and restart
the Airflow components with the new `PB09_MODE`.

## Task boundaries and recovery

| DOC-04 task | Operation |
| --- | --- |
| T01 `select_batch` | Read the active source and durable checkpoint. Persist the historical assignment by Airflow run ID. |
| T02 `reserve_batch` | Check the assignment and reserve its UUID4 attempt in the warehouse-specific local journal. A local owner marker and file lock serialize orchestration on this host. |
| T03 `validate_input` | Verify source metadata, partition manifest and file checksums, schema, row counts and event-day membership. |
| T04 `spark_transform` | Run PB06 v1.2.0 for the assigned window in its isolated Spark interpreter. |
| T05 `verify_outputs` | Pin the output manifest and run PB08 artifact and lineage validation. |
| T06 `stage_warehouse` | Persist validated staging and its owning run and attempt in PostgreSQL. |
| T07 `publish_batch` | Recheck the staged rows and use the PB08 transaction to resolve dimensions, reconcile facts, mark commit and advance the checkpoint. |
| T08 `report_run` | Read actual warehouse state and record run outcomes in Airflow and a local JSON journal. A failed upstream run remains failed, even if reporting ran. |

The standard schedule is `0 0 * * *` UTC. The demo schedule is
`* * * * *`. They are alternative modes of the same DAG. Catchup is off,
maximum active runs is one, and each task allows two retries with an initial
60-second exponential backoff. Airflow's logical date is a scheduling label.
The window always comes from the warehouse checkpoint saved for that run.
Empty windows commit zero facts. Exhausted checkpoints produce explicit no-op
runs. Pause the schedule when no more replay is needed.

Keep the journals under `data/attempts/pb09/<warehouse-project>/` with their
output directories. A transformation failure stays in the Airflow log and
journal before T06, so it has no database attempt. A T07 failure rolls back
facts and checkpoint changes, then records the failed attempt and removes its
owned stage in a separate transaction. A retry keeps the run's batch but
allocates a new UUID and regenerates that window's artifact if PostgreSQL
recorded the previous attempt as failed. A retry after commit instead
matches the committed attempt and checksum and returns a no-op with the
checkpoint intact.

After an interruption, inspect the Airflow run, journal and warehouse
batch/attempt/checkpoint before clearing failed tasks on that same run.
Retain its artifact to prove the identity of a committed attempt.
Resume the same owner for a staged attempt. A new run cannot steal it.
If the local owner marker survives a worker crash, recover the recorded run
first. Coordinate machine or database operator access before any manual
owner release. The journal lock is local. PostgreSQL is the durable
publication authority.

## Bounded scheduler test and failure fixtures

Use a new `retailinsight-pb09-test-*` project name, distinct `AIRFLOW_HOME`,
distinct ports if stacks run together, and a new fixture path:

```bash
export PB07_PROJECT=retailinsight-pb09-test-local
export AIRFLOW_HOME="$PWD/data/attempts/airflow/pb09-local-fixture"
export PB09_FIXTURE_ROOT="$PWD/data/attempts/pb09-local-fixture"
export PB09_MODE=demo
bash infra/postgres/db.sh up
bash infra/postgres/db.sh migrate
PYTHONPATH=. .venv/bin/python tests/integration/pb09_fixture.py "$PB09_FIXTURE_ROOT"
bash airflow/pb09.sh db migrate
bash airflow/pb09.sh serve
```

In another terminal with the same settings, unpause
`retailinsight_replay`, observe one `scheduled` run in Airflow, then
pause it. The fixture has only two populated dates with a contiguous empty
window between them, followed by an exhausted state. Run the remaining
windows with the manual command above while the demo stays paused.
For fault tests, start new isolated fixture warehouses and run
`dags test` with `--conf '{"fault":"transform"}'` or
`--conf '{"fault":"before_and_after"}'`. The second test injects a
transaction failure and then a lost success acknowledgement, in the same
Airflow run. The fixture and fault switches are rejected for the historical
warehouse. Allow time for Airflow's retry delays to elapse.

[PB09 execution evidence](../docs/sprints/sprint-02/pb09-execution.md)
