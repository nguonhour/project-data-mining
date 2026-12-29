-- Values are bound by psql's SQL literal quoting.
BEGIN;
CREATE TEMP TABLE pb08_request ON COMMIT DROP AS SELECT
    :'snapshot'::text AS snapshot_id, :'batch'::text AS batch_id, :'attempt'::uuid AS attempt_id,
    :'rule'::text AS rule_version, :'run'::text AS run_id, :'start'::date AS window_start,
    :'end'::date AS window_end, :'manifest_path'::text AS manifest_path,
    :'checksum'::text AS checksum, :'report_path'::text AS report_path,
    :'input'::bigint AS input_rows, :'accepted'::bigint AS accepted_rows,
    :'quarantine'::bigint AS quarantined_rows, :'amount'::numeric(38,4) AS amount,
    :'dq11'::bigint AS dq11_rows, :'unknown'::bigint AS unknown_rows;
