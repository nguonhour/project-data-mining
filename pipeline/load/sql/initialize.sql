BEGIN;
DO $$
BEGIN
    IF to_regclass('retail_control.replay_checkpoint') IS NULL OR
       to_regclass('retail_stage.accepted_line') IS NULL OR
       obj_description(to_regclass('retail_dw.v_active_transactions'), 'pg_class')
         IS DISTINCT FROM 'Migration 002_dq11_merchandise_metrics' THEN
        RAISE EXCEPTION 'Apply warehouse migrations 001 and 002 before publication';
    END IF;
END $$;
CREATE TEMP TABLE pb08_source ON COMMIT DROP AS SELECT
    :'snapshot'::text AS snapshot_id, :'url'::text AS source_url, :'filename'::text AS source_file,
    :'bytes'::bigint AS size_bytes, :'acquired'::timestamptz AS acquired_at,
    :'first'::date AS first_event_date, :'last'::date AS end_event_date;
INSERT INTO retail_control.source_snapshot
SELECT snapshot_id, source_url, source_file, size_bytes, acquired_at, first_event_date, end_event_date, true
FROM pb08_source ON CONFLICT (snapshot_id) DO NOTHING;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pb08_source r JOIN retail_control.source_snapshot s USING (snapshot_id)
        WHERE s.is_active AND (s.source_url,s.source_file,s.size_bytes,s.acquired_at,s.first_event_date,s.end_event_date)
           = (r.source_url,r.source_file,r.size_bytes,r.acquired_at,r.first_event_date,r.end_event_date)
    ) THEN RAISE EXCEPTION 'Registered source metadata or active snapshot differs'; END IF;
END $$;
INSERT INTO retail_control.replay_checkpoint (snapshot_id,next_window_start)
SELECT snapshot_id,first_event_date FROM pb08_source
ON CONFLICT (snapshot_id) DO NOTHING;
COMMIT;
