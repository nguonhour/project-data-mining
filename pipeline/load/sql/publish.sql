CREATE TEMP TABLE pb08_input ON COMMIT DROP AS
SELECT a.* FROM pb08_payload
CROSS JOIN LATERAL jsonb_populate_record(NULL::retail_stage.accepted_line,payload) a;

INSERT INTO retail_stage.accepted_line (
    attempt_id,batch_id,snapshot_id,row_id,source_sheet,source_row_number,invoice_no,
    stock_code,description,customer_id,country_name,invoice_date,quantity,unit_price,
    is_cancellation,record_status,dq_reason
)
SELECT attempt_id,batch_id,snapshot_id,row_id,source_sheet,source_row_number,invoice_no,
       stock_code,description,customer_id,country_name,invoice_date,quantity,unit_price,
       is_cancellation,record_status,dq_reason
FROM pb08_input;

DO $$
DECLARE r pb08_request%ROWTYPE;
BEGIN
    SELECT * INTO STRICT r FROM pb08_request;
    IF (SELECT (count(*),coalesce(sum(sales_amount),0)) FROM retail_stage.accepted_line
        WHERE attempt_id=r.attempt_id) IS DISTINCT FROM ROW(r.accepted_rows,r.amount)
        OR EXISTS (
            SELECT * FROM pb08_input
            EXCEPT SELECT * FROM retail_stage.accepted_line WHERE attempt_id=r.attempt_id
        ) THEN RAISE EXCEPTION 'Source-to-stage reconciliation failed'; END IF;
END $$;
UPDATE retail_control.etl_attempt a SET state='STAGED',heartbeat_at=clock_timestamp()
FROM pb08_request r WHERE a.attempt_id=r.attempt_id;
UPDATE retail_control.etl_batch b SET state='STAGED' FROM pb08_request r WHERE b.batch_id=r.batch_id;

INSERT INTO retail_dw.dim_date (date_key,full_date)
SELECT to_char(window_start,'YYYYMMDD')::integer,window_start FROM pb08_request
ON CONFLICT (full_date) DO NOTHING;

-- First nonblank description in deterministic source order fills an absent value.
INSERT INTO retail_dw.dim_product (stock_code,description)
SELECT DISTINCT ON (stock_code) stock_code,
       CASE WHEN btrim(description) <> '' THEN description END
FROM pb08_input
ORDER BY stock_code, (NULLIF(btrim(description),'') IS NULL), source_sheet COLLATE "C",source_row_number,row_id
ON CONFLICT (stock_code) DO UPDATE SET description=EXCLUDED.description
WHERE dim_product.description IS NULL AND EXCLUDED.description IS NOT NULL;

INSERT INTO retail_dw.dim_customer (customer_id)
SELECT DISTINCT customer_id FROM pb08_input WHERE btrim(customer_id) <> ''
ORDER BY customer_id ON CONFLICT (customer_id) DO NOTHING;
INSERT INTO retail_dw.dim_country (country_name)
SELECT DISTINCT country_name FROM pb08_input WHERE btrim(country_name) <> ''
ORDER BY country_name ON CONFLICT (country_name) DO NOTHING;

CREATE TEMP TABLE pb08_expected ON COMMIT DROP AS
SELECT a.row_id,a.snapshot_id,a.source_sheet,a.source_row_number,a.batch_id,a.attempt_id,
       r.rule_version,a.invoice_no,a.invoice_date,d.date_key,p.product_key,
       coalesce(c.customer_key,0) AS customer_key,coalesce(n.country_key,0) AS country_key,
       a.quantity,a.unit_price,a.sales_amount,a.is_cancellation,a.record_status,a.dq_reason
FROM retail_stage.accepted_line a JOIN pb08_request r USING (attempt_id,batch_id,snapshot_id)
JOIN retail_dw.dim_date d ON d.full_date=a.invoice_date::date
JOIN retail_dw.dim_product p USING (stock_code)
LEFT JOIN retail_dw.dim_customer c ON c.customer_id=a.customer_id
LEFT JOIN retail_dw.dim_country n ON n.country_name=a.country_name;

-- A conflict is an error. Idempotence is established by the committed control record.
INSERT INTO retail_dw.fact_sales (
    row_id,snapshot_id,source_sheet,source_row_number,batch_id,attempt_id,rule_version,
    invoice_no,invoice_date,date_key,product_key,customer_key,country_key,
    quantity,unit_price,is_cancellation,record_status,dq_reason
)
SELECT row_id,snapshot_id,source_sheet,source_row_number,batch_id,attempt_id,rule_version,
       invoice_no,invoice_date,date_key,product_key,customer_key,country_key,
       quantity,unit_price,is_cancellation,record_status,dq_reason
FROM pb08_expected;

DO $$
DECLARE r pb08_request%ROWTYPE;
BEGIN
    SELECT * INTO STRICT r FROM pb08_request;
    IF (SELECT (count(*),coalesce(sum(sales_amount),0)) FROM retail_dw.fact_sales WHERE batch_id=r.batch_id)
            IS DISTINCT FROM ROW(r.accepted_rows,r.amount)
       OR (SELECT count(*) FROM pb08_expected) <> r.accepted_rows
       OR EXISTS (
           SELECT * FROM pb08_expected
           EXCEPT SELECT row_id,snapshot_id,source_sheet,source_row_number,batch_id,attempt_id,rule_version,
                         invoice_no,invoice_date,date_key,product_key,customer_key,country_key,
                         quantity,unit_price,sales_amount,is_cancellation,record_status,dq_reason
                  FROM retail_dw.fact_sales WHERE batch_id=r.batch_id
       ) THEN RAISE EXCEPTION 'Stage-to-fact reconciliation failed'; END IF;
END $$;

UPDATE retail_control.etl_attempt a SET state='COMMITTED',finished_at=clock_timestamp(),
    heartbeat_at=clock_timestamp() FROM pb08_request r WHERE a.attempt_id=r.attempt_id;
UPDATE retail_control.etl_batch b SET state='COMMITTED',active_attempt_id=NULL,
    committed_attempt_id=r.attempt_id,committed_at=clock_timestamp(),committed_rule_version=r.rule_version
FROM pb08_request r WHERE b.batch_id=r.batch_id;

DO $$
DECLARE r pb08_request%ROWTYPE;
BEGIN
    SELECT * INTO STRICT r FROM pb08_request;
    IF EXISTS (
        SELECT FROM pb08_expected e LEFT JOIN retail_dw.v_active_transactions t USING (row_id)
        WHERE t.dq11_review_status IS DISTINCT FROM CASE
            WHEN 'DQ11_PRODUCT_CODE_REVIEW'=ANY(string_to_array(e.dq_reason,',')) THEN 'unresolved'
            WHEN e.dq_reason IS NULL THEN 'unknown' ELSE 'clear' END
        OR (t.dq11_review_status='clear') IS DISTINCT FROM EXISTS (
            SELECT FROM retail_dw.v_active_sales v WHERE v.row_id=e.row_id
        )
    ) THEN RAISE EXCEPTION 'DQ11 review or merchandise eligibility reconciliation failed'; END IF;
END $$;

UPDATE retail_control.replay_checkpoint p SET next_window_start=r.window_end,
    exhausted=(r.window_end=s.end_event_date),updated_at=clock_timestamp()
FROM pb08_request r JOIN retail_control.source_snapshot s USING (snapshot_id)
WHERE p.snapshot_id=r.snapshot_id;
\if :fail_before_commit
DO $$ BEGIN RAISE EXCEPTION 'PB08 test failure before commit'; END $$;
\endif

SELECT json_build_object('outcome','committed','batch_id',r.batch_id,'attempt_id',r.attempt_id,
    'checkpoint_before',r.window_start,'checkpoint_after',p.next_window_start,
    'exhausted',p.exhausted,'staged_rows',r.accepted_rows,'fact_rows',(SELECT count(*) FROM pb08_expected),
    'quarantined_rows',r.quarantined_rows,'signed_amount',r.amount::text,
    'dq11_rows',r.dq11_rows,'unknown_review_rows',r.unknown_rows)
FROM pb08_request r JOIN retail_control.replay_checkpoint p USING (snapshot_id);
COMMIT;
\endif
