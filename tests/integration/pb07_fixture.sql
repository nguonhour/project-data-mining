BEGIN;

CREATE FUNCTION pg_temp.require(ok boolean, message text) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    IF ok IS DISTINCT FROM true THEN
        RAISE EXCEPTION '%', message;
    END IF;
END;
$$;

CREATE FUNCTION pg_temp.expect_error(statement text, expected text) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE statement;
    EXCEPTION WHEN OTHERS THEN
        IF SQLSTATE = expected THEN RETURN; END IF;
        RAISE;
    END;
    RAISE EXCEPTION 'Expected SQLSTATE % for %', expected, statement;
END;
$$;

INSERT INTO retail_control.source_snapshot
VALUES (repeat('a', 64), 'fixture', 'fixture.xlsx', 1, now(), '2009-12-01', '2009-12-03', true);
INSERT INTO retail_control.etl_batch (batch_id, snapshot_id, window_start, window_end)
VALUES (repeat('b', 64), repeat('a', 64), '2009-12-01', '2009-12-02'),
       (repeat('c', 64), repeat('a', 64), '2009-12-02', '2009-12-03');
INSERT INTO retail_control.etl_attempt (attempt_id, batch_id, rule_version, airflow_run_id, state)
VALUES ('00000000-0000-4000-8000-000000000001', repeat('b', 64), 'fixture', 'fixture', 'RUNNING'),
       ('00000000-0000-4000-8000-000000000002', repeat('c', 64), 'fixture', 'fixture', 'RUNNING');

INSERT INTO retail_stage.accepted_line (
    attempt_id, batch_id, snapshot_id, row_id, source_sheet, source_row_number,
    invoice_no, stock_code, invoice_date, quantity, unit_price, is_cancellation, record_status
)
VALUES ('00000000-0000-4000-8000-000000000001', repeat('b', 64), repeat('a', 64),
        repeat('1', 64), 'Fixture', 2, '100', '85123A', '2009-12-01 09:00', 3, 10.1234, false, 'sale'),
       ('00000000-0000-4000-8000-000000000001', repeat('b', 64), repeat('a', 64),
        repeat('2', 64), 'Fixture', 3, 'C100', '85123A', '2009-12-01 10:00', -1, 10.1234, true, 'cancellation'),
       ('00000000-0000-4000-8000-000000000001', repeat('b', 64), repeat('a', 64),
        repeat('3', 64), 'Fixture', 4, '101', '85123A', '2009-12-01 10:00', -1, 7.5000, false, 'adjustment');

SELECT pg_temp.require((SELECT SUM(sales_amount) = 12.7468 FROM retail_stage.accepted_line), 'Stage signed sum');
SELECT pg_temp.expect_error('UPDATE retail_stage.accepted_line SET sales_amount=1', '428C9');
SELECT pg_temp.expect_error('UPDATE retail_stage.accepted_line SET unit_price=100000000000000', '22003');
SELECT pg_temp.expect_error('UPDATE retail_stage.accepted_line SET invoice_no=''''', '23514');
SELECT pg_temp.expect_error('UPDATE retail_stage.accepted_line SET is_cancellation=NOT is_cancellation', '23514');
SELECT pg_temp.expect_error('UPDATE retail_stage.accepted_line SET source_row_number=2 WHERE source_row_number=3', '23505');
SELECT pg_temp.expect_error($sql$
    UPDATE retail_stage.accepted_line SET batch_id=repeat('c',64)
$sql$, '23503');
SELECT pg_temp.expect_error('UPDATE retail_control.etl_batch SET window_end=window_end+1', '23514');
SELECT pg_temp.expect_error('UPDATE retail_control.etl_batch SET state=''COMMITTED''', '23514');
SELECT pg_temp.expect_error('UPDATE retail_control.etl_attempt SET input_rows=2, accepted_rows=2, quarantined_rows=1', '23514');
SELECT pg_temp.expect_error($sql$
    INSERT INTO retail_control.source_snapshot
    SELECT repeat('d',64), source_url, source_file, size_bytes, acquired_at, first_event_date, end_event_date, true
    FROM retail_control.source_snapshot
$sql$, '23505');

-- PB06 writes an empty string for no reasons. Null simulates missing metadata.
UPDATE retail_stage.accepted_line SET dq_reason='';
INSERT INTO retail_stage.accepted_line (
    attempt_id, batch_id, snapshot_id, row_id, source_sheet, source_row_number,
    invoice_no, stock_code, invoice_date, quantity, unit_price, is_cancellation, record_status, dq_reason
)
SELECT '00000000-0000-4000-8000-000000000001', repeat('b',64), repeat('a',64),
       repeat(v.id,64), 'Fixture', v.source_row, v.invoice, 'BANK CHARGES',
       '2009-12-01 11:00'::timestamp, v.qty, v.price, v.cancelled, v.status, v.reason
FROM (VALUES
    ('4', 5, '102', 2, 8.0000, false, 'sale', 'DQ04_MISSING_CUSTOMER_RETAINED,DQ11_PRODUCT_CODE_REVIEW'),
    ('5', 6, 'C102', -1, 4.0000, true, 'cancellation', 'DQ11_PRODUCT_CODE_REVIEW'),
    ('6', 7, '103', 1, 9.0000, false, 'sale', NULL),
    ('7', 8, '104', 1, 11.0000, false, 'sale', '')
) v(id, source_row, invoice, qty, price, cancelled, status, reason);

INSERT INTO retail_dw.dim_product (stock_code) VALUES ('85123A');
INSERT INTO retail_dw.dim_product (stock_code) VALUES ('BANK CHARGES');
INSERT INTO retail_dw.dim_customer (customer_id) VALUES ('12345');
INSERT INTO retail_dw.dim_country (country_name) VALUES ('United Kingdom');
SELECT pg_temp.require((SELECT year=2009 AND quarter=4 AND month=12 AND day=1 AND iso_day_of_week=2
    FROM retail_dw.v_dim_date WHERE date_key=20091201), 'Derived date attributes');
INSERT INTO retail_dw.fact_sales (
    row_id, snapshot_id, source_sheet, source_row_number, batch_id, attempt_id, rule_version,
    invoice_no, invoice_date, date_key, product_key, customer_key, country_key,
    quantity, unit_price, is_cancellation, record_status, dq_reason
)
SELECT s.row_id, s.snapshot_id, s.source_sheet, s.source_row_number, s.batch_id, s.attempt_id,
       CASE WHEN s.source_row_number=8 THEN 'pb06-v1.0.0' ELSE 'pb06-v1.2.0' END,
       s.invoice_no, s.invoice_date, 20091201, p.product_key,
       CASE WHEN s.record_status='sale' THEN (SELECT customer_key FROM retail_dw.dim_customer WHERE customer_id='12345') ELSE 0 END,
       CASE WHEN s.record_status='sale' THEN (SELECT country_key FROM retail_dw.dim_country WHERE country_name='United Kingdom') ELSE 0 END,
       s.quantity, s.unit_price, s.is_cancellation, s.record_status, s.dq_reason
FROM retail_stage.accepted_line s JOIN retail_dw.dim_product p USING (stock_code);

SELECT pg_temp.require((SELECT COUNT(*)=0 FROM retail_dw.v_active_sales), 'Uncommitted rows hidden');
SELECT pg_temp.expect_error('UPDATE retail_dw.fact_sales SET customer_key=-1', '23503');
SELECT pg_temp.expect_error('UPDATE retail_dw.fact_sales SET date_key=20091202', '23514');
SELECT pg_temp.expect_error($sql$
    UPDATE retail_dw.fact_sales SET row_id=repeat('1',64) WHERE source_row_number=3
$sql$, '23505');
SELECT pg_temp.expect_error('UPDATE retail_dw.fact_sales SET source_row_number=2 WHERE source_row_number=3', '23505');

UPDATE retail_control.etl_batch
SET state='COMMITTED', committed_attempt_id='00000000-0000-4000-8000-000000000001',
    committed_at=now(), committed_rule_version='pb06-v1.2.0'
WHERE batch_id=repeat('b',64);

SELECT pg_temp.require((SELECT COUNT(*)=3 AND count(*) FILTER (WHERE country_name='Unknown')=2
    AND count(*) FILTER (WHERE country_name='United Kingdom')=1
    FROM retail_dw.v_active_sales), 'Committed active facts and country join');
SELECT pg_temp.require((SELECT
    gross_sales_gbp=30.3702 AND cancellation_amount_gbp=10.1234 AND net_sales_gbp=20.2468
    AND order_count=1 AND identified_customers=1 AND cancellation_invoice_count=1
    FROM retail_dw.v_daily_sales WHERE full_date='2009-12-01'), 'Daily sales metrics');
SELECT pg_temp.require((SELECT count(*)=7 AND sum(sales_amount)=44.7468
    AND count(*) FILTER (WHERE dq11_review_status='unresolved')=2
    AND count(*) FILTER (WHERE dq11_review_status='unknown')=2
    FROM retail_dw.v_active_transactions), 'Full signed reconciliation and review statuses');
SELECT pg_temp.require((SELECT sum(sales_amount)=44.7468
    FROM retail_stage.accepted_line), 'Full staging signed amount');
SELECT pg_temp.require(NOT EXISTS (
    SELECT FROM retail_stage.accepted_line s FULL JOIN retail_dw.fact_sales f USING (row_id)
    WHERE s.row_id IS NULL OR f.row_id IS NULL OR
        (s.source_sheet, s.source_row_number, s.sales_amount, s.dq_reason)
        IS DISTINCT FROM (f.source_sheet, f.source_row_number, f.sales_amount, f.dq_reason)
), 'Staging and facts preserve exact IDs, lineage, amounts and reason codes');
SELECT pg_temp.require((SELECT count(*)=1 AND sum(quantity)=3
    FROM retail_dw.v_active_sales WHERE record_status='sale'), 'Product units use eligible lines');
SELECT pg_temp.require((SELECT count(DISTINCT invoice_no)=2
    FROM retail_dw.v_active_sales WHERE record_status IN ('sale','cancellation')), 'Cancellation share denominator');
UPDATE retail_dw.fact_sales SET dq_reason=NULL;
SELECT pg_temp.require((SELECT gross_sales_gbp=0 AND cancellation_amount_gbp=0
    AND net_sales_gbp=0 AND order_count=0 AND identified_customers=0 AND cancellation_invoice_count=0
    FROM retail_dw.v_daily_sales WHERE full_date='2009-12-01'), 'Dates with only unknown lines retain a zero KPI row');
UPDATE retail_control.source_snapshot SET is_active=false;
SELECT pg_temp.require((SELECT COUNT(*)=0 FROM retail_dw.v_active_sales), 'Inactive snapshot hidden');
SELECT pg_temp.require((SELECT COUNT(*)=0 FROM retail_dw.v_active_transactions), 'Inactive transactions hidden');

ROLLBACK;
