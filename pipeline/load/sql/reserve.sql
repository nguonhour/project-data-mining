DO $$
DECLARE
    r pb08_request%ROWTYPE;
    s retail_control.source_snapshot%ROWTYPE;
    p retail_control.replay_checkpoint%ROWTYPE;
    b retail_control.etl_batch%ROWTYPE;
BEGIN
    SELECT * INTO STRICT r FROM pb08_request;
    SELECT * INTO STRICT p FROM retail_control.replay_checkpoint WHERE snapshot_id=r.snapshot_id FOR UPDATE;
    SELECT * INTO STRICT s FROM retail_control.source_snapshot WHERE snapshot_id=r.snapshot_id FOR SHARE;
    IF NOT s.is_active OR r.window_start < s.first_event_date OR r.window_end > s.end_event_date THEN
        RAISE EXCEPTION 'Window outside the active snapshot';
    END IF;
    SELECT * INTO b FROM retail_control.etl_batch WHERE batch_id=r.batch_id FOR UPDATE;
    IF FOUND AND (b.snapshot_id,b.window_start,b.window_end) <> (r.snapshot_id,r.window_start,r.window_end) THEN
        RAISE EXCEPTION 'Batch identity conflicts with existing window';
    END IF;
    IF b.state='COMMITTED' THEN
        IF b.committed_rule_version=r.rule_version AND b.committed_attempt_id=r.attempt_id AND EXISTS (
            SELECT FROM retail_control.etl_attempt
            WHERE attempt_id=r.attempt_id AND state='COMMITTED' AND manifest_sha256=r.checksum
        ) THEN RETURN; END IF;
        RAISE EXCEPTION 'Batch already committed with a different artifact or rule version';
    END IF;
    IF p.exhausted OR p.next_window_start <> r.window_start THEN
        RAISE EXCEPTION 'Unexpected batch window: checkpoint expects %', p.next_window_start;
    END IF;
    IF b.state='STAGED' AND b.active_attempt_id=r.attempt_id AND EXISTS (
        SELECT FROM retail_control.etl_attempt
        WHERE attempt_id=r.attempt_id AND state='STAGED' AND manifest_sha256=r.checksum
          AND rule_version=r.rule_version AND airflow_run_id=r.run_id
    ) THEN RETURN; END IF;
    IF b.active_attempt_id IS NOT NULL OR (b.state IS NOT NULL AND b.state NOT IN ('PENDING','FAILED')) THEN
        RAISE EXCEPTION 'Batch already reserved or in an unexpected state';
    END IF;
    IF EXISTS (SELECT FROM retail_control.etl_attempt WHERE attempt_id=r.attempt_id) THEN
        RAISE EXCEPTION 'Attempt ID already used; retry with a new verified attempt artifact';
    END IF;
    IF b.batch_id IS NULL THEN
        INSERT INTO retail_control.etl_batch (batch_id,snapshot_id,window_start,window_end)
        VALUES (r.batch_id,r.snapshot_id,r.window_start,r.window_end);
    END IF;
    INSERT INTO retail_control.etl_attempt (
        attempt_id,batch_id,rule_version,airflow_run_id,state,manifest_path,
        manifest_sha256,input_rows,accepted_rows,quarantined_rows,accepted_signed_amount,dq_report_path
    ) VALUES (
        r.attempt_id,r.batch_id,r.rule_version,r.run_id,'VALIDATED',r.manifest_path,
        r.checksum,r.input_rows,r.accepted_rows,r.quarantined_rows,r.amount,r.report_path
    );
    UPDATE retail_control.etl_batch SET state='VALIDATED',active_attempt_id=r.attempt_id
    WHERE batch_id=r.batch_id;
END $$;
SELECT state='COMMITTED' AS duplicate,state='STAGED' AS staged
FROM retail_control.etl_batch JOIN pb08_request USING (batch_id) \gset
\if :duplicate
SELECT json_build_object('outcome','already_committed','batch_id',r.batch_id,
    'attempt_id',r.attempt_id,'checkpoint',p.next_window_start)
FROM pb08_request r JOIN retail_control.replay_checkpoint p USING (snapshot_id);
COMMIT;
\else
