CREATE TEMP TABLE pb08_input ON COMMIT DROP AS
SELECT a.* FROM pb08_payload
CROSS JOIN LATERAL jsonb_populate_record(NULL::retail_stage.accepted_line,payload) a;

\if :staged
\else
INSERT INTO retail_stage.accepted_line (
    attempt_id,batch_id,snapshot_id,row_id,source_sheet,source_row_number,invoice_no,
    stock_code,description,customer_id,country_name,invoice_date,quantity,unit_price,
    is_cancellation,record_status,dq_reason
)
SELECT attempt_id,batch_id,snapshot_id,row_id,source_sheet,source_row_number,invoice_no,
       stock_code,description,customer_id,country_name,invoice_date,quantity,unit_price,
       is_cancellation,record_status,dq_reason
FROM pb08_input;
\endif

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

