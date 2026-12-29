-- A new transaction after rollback. Never overwrite committed or owned work.
SELECT p.next_window_start FROM retail_control.replay_checkpoint p
JOIN pb08_request r USING (snapshot_id) FOR UPDATE OF p;

-- Discard persisted T06 staging only for the exact owning attempt and run.
WITH failed AS (
    UPDATE retail_control.etl_attempt a SET state='FAILED',finished_at=clock_timestamp(),error_reason=:'error'
    FROM pb08_request r JOIN retail_control.etl_batch b USING (batch_id,snapshot_id)
    JOIN retail_control.replay_checkpoint p USING (snapshot_id)
    WHERE a.attempt_id=r.attempt_id AND b.active_attempt_id=a.attempt_id
      AND a.state='STAGED' AND b.state='STAGED' AND p.next_window_start=r.window_start
      AND a.manifest_sha256=r.checksum AND a.airflow_run_id=r.run_id
    RETURNING a.attempt_id,a.batch_id
), cleared AS (
    DELETE FROM retail_stage.accepted_line s USING failed f WHERE s.attempt_id=f.attempt_id
)
UPDATE retail_control.etl_batch b SET state='FAILED',active_attempt_id=NULL
FROM failed f WHERE b.batch_id=f.batch_id;

INSERT INTO retail_control.etl_batch (batch_id,snapshot_id,window_start,window_end,state)
SELECT r.batch_id,r.snapshot_id,r.window_start,r.window_end,'FAILED'
FROM pb08_request r JOIN retail_control.replay_checkpoint p USING (snapshot_id)
WHERE p.next_window_start=r.window_start AND NOT p.exhausted
ON CONFLICT (batch_id) DO NOTHING;

WITH failed AS (
    INSERT INTO retail_control.etl_attempt (
        attempt_id,batch_id,rule_version,airflow_run_id,state,manifest_path,manifest_sha256,
        input_rows,accepted_rows,quarantined_rows,accepted_signed_amount,dq_report_path,finished_at,error_reason
    )
    SELECT r.attempt_id,r.batch_id,r.rule_version,r.run_id,'FAILED',r.manifest_path,r.checksum,
           r.input_rows,r.accepted_rows,r.quarantined_rows,r.amount,r.report_path,clock_timestamp(),:'error'
    FROM pb08_request r JOIN retail_control.replay_checkpoint p USING (snapshot_id)
    JOIN retail_control.etl_batch b USING (batch_id,snapshot_id,window_start,window_end)
    WHERE p.next_window_start=r.window_start AND NOT p.exhausted
      AND b.active_attempt_id IS NULL AND b.state IN ('PENDING','FAILED')
    ON CONFLICT (attempt_id) DO NOTHING
    RETURNING batch_id
)
UPDATE retail_control.etl_batch b SET state='FAILED' FROM failed f WHERE b.batch_id=f.batch_id;
COMMIT;
