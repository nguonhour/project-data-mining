# Resume the PB15 isolated backfill

From the repository root, use the preserved
`retailinsight-pb15-backfill-pilot_warehouse` volume and the same ignored
PostgreSQL environment file, verified raw and staged manifests, and three PB15
directories under `data/attempts/`. Replay uses the PB09 adapter with
`.venv` and `.venv-pb06` and a Java 21 runtime. See the
[final verification record](final-release-verification.md) and
[Airflow recovery guide](../../../airflow/README.md).

The procedure below runs an operator-selected number of contiguous windows
in Bash. It uses the database checkpoint and the original run ID format.
Each completed window persists its journal and checkpoint before the next
one begins. Set `PB15_WINDOWS` to 1 for a bounded continuation or 560 for
the remaining scope as of the recorded May 29, 2010 checkpoint.

```bash
set -euo pipefail
export PB07_PROJECT=retailinsight-pb15-backfill-pilot
export SPARK_LOCAL_IP=127.0.0.1
docker volume inspect "${PB07_PROJECT}_warehouse" >/dev/null
bash infra/postgres/db.sh up
journal="data/attempts/pb09/$PB07_PROJECT"
test ! -e "$journal/owner.json" || {
  echo 'Inspect the existing owner and recover its run before advancing.'
  exit 1
}
for ((i=0; i<${PB15_WINDOWS:-1}; i++)); do
  checkpoint=$(bash infra/postgres/db.sh sql -Atqc "
    SELECT p.next_window_start, p.exhausted
    FROM retail_control.replay_checkpoint p
    JOIN retail_control.source_snapshot s USING (snapshot_id)
    WHERE s.is_active AND s.snapshot_id =
      'bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980'")
  IFS='|' read -r day exhausted <<< "$checkpoint"
  [[ "$day" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || exit 1
  [[ "$exhausted" == t ]] && break
  [[ "$exhausted" == f ]] || exit 1
  run="pb15-direct-$day"
  for task in select_batch reserve_batch validate_input spark_transform \
              verify_outputs stage_warehouse publish_batch; do
    .venv/bin/python -m pipeline.orchestration.replay "$task" "$run"
  done
  .venv/bin/python -m pipeline.orchestration.replay report_run "$run" --confirmed
done
bash infra/postgres/db.sh sql -Atqc   'SELECT next_window_start, exhausted FROM retail_control.replay_checkpoint'
```

If execution stops before reporting finishes, inspect the journal's owner
and the durable batch/attempt state. Recover the same run using the operator
guide before starting a new day. Keep the named volume and generated
artifacts. At full exhaustion, reconcile the source IDs against accepted
and quarantine outputs and benchmark all five API routes over the complete
loaded date range.
