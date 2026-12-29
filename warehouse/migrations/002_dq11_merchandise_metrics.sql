-- PB07: keep all active transactions available and gate merchandise analytics.
BEGIN;

CREATE VIEW retail_dw.v_active_transactions AS
SELECT f.row_id, f.invoice_no, f.invoice_date, d.full_date,
       f.product_key, p.stock_code, p.description,
       f.customer_key, f.country_key, COALESCE(c.country_name,'Unknown') AS country_name,
       f.quantity, f.unit_price, f.sales_amount, f.is_cancellation, f.record_status,
       f.dq_reason,
       CASE
           WHEN 'DQ11_PRODUCT_CODE_REVIEW' = ANY (string_to_array(f.dq_reason, ',')) THEN 'unresolved'
           WHEN f.dq_reason IS NULL OR f.rule_version <> 'pb06-v1.2.0' THEN 'unknown'
           ELSE 'clear'
       END AS dq11_review_status
FROM retail_dw.fact_sales f
JOIN retail_control.source_snapshot s ON s.snapshot_id=f.snapshot_id AND s.is_active
JOIN retail_control.etl_batch b ON b.batch_id=f.batch_id AND b.state='COMMITTED'
JOIN retail_dw.dim_date d ON d.date_key=f.date_key
JOIN retail_dw.dim_product p ON p.product_key=f.product_key
JOIN retail_dw.dim_country c ON c.country_key=f.country_key;

CREATE OR REPLACE VIEW retail_dw.v_active_sales AS
SELECT row_id, invoice_no, invoice_date, full_date, product_key, stock_code,
       description, customer_key, country_key, country_name, quantity, unit_price,
       sales_amount, is_cancellation, record_status
FROM retail_dw.v_active_transactions WHERE dq11_review_status='clear';

CREATE OR REPLACE VIEW retail_dw.v_daily_sales AS
SELECT dates.full_date,
       COALESCE(SUM(a.sales_amount) FILTER (WHERE a.record_status='sale'),0) AS gross_sales_gbp,
       COALESCE(-SUM(a.sales_amount) FILTER (WHERE a.record_status='cancellation'),0) AS cancellation_amount_gbp,
       COALESCE(SUM(a.sales_amount) FILTER (WHERE a.record_status IN ('sale','cancellation')),0) AS net_sales_gbp,
       COUNT(DISTINCT a.invoice_no) FILTER (WHERE a.record_status='sale') AS order_count,
       COUNT(DISTINCT a.customer_key) FILTER (WHERE a.record_status='sale' AND a.customer_key<>0) AS identified_customers,
       COUNT(DISTINCT a.invoice_no) FILTER (WHERE a.record_status='cancellation') AS cancellation_invoice_count
FROM (SELECT DISTINCT full_date FROM retail_dw.v_active_transactions) dates
LEFT JOIN retail_dw.v_active_sales a USING (full_date)
GROUP BY dates.full_date;

COMMENT ON VIEW retail_dw.v_active_transactions IS 'Migration 002_dq11_merchandise_metrics';
COMMIT;
