#!/usr/bin/env bash
# Emit one psql session so the advisory lock covers inspection and both commits.
set -euo pipefail
cmp warehouse/migrations/001_initial_schema.sql docs/plan/RetailInsight_DOC-05_PostgreSQL_Schema_V1.0.sql

cat <<'SQL'
SELECT pg_advisory_lock(70307002);
SELECT NOT EXISTS (
    SELECT FROM pg_namespace WHERE nspname IN ('retail_dw','retail_control','retail_stage')
) AS install_baseline \gset
\if :install_baseline
\echo Applying 001_initial_schema
SQL
cat warehouse/migrations/001_initial_schema.sql
cat <<'SQL'
\else
DO $guard$
BEGIN
    IF EXISTS (
        SELECT FROM unnest(ARRAY[
            'retail_control.source_snapshot','retail_control.replay_checkpoint',
            'retail_control.etl_batch','retail_control.etl_attempt','retail_stage.accepted_line',
            'retail_dw.dim_date','retail_dw.dim_product','retail_dw.dim_customer',
            'retail_dw.dim_country','retail_dw.fact_sales','retail_dw.v_dim_date',
            'retail_dw.v_active_sales','retail_dw.v_daily_sales'
        ]) name WHERE to_regclass(name) IS NULL
    ) THEN
        RAISE EXCEPTION 'Incomplete migration 001 objects. Inspect the database before retrying.';
    END IF;
END
$guard$;
\echo Recognized 001_initial_schema
\endif

SELECT to_regclass('retail_dw.v_active_transactions') IS NULL AS install_dq11 \gset
\if :install_dq11
\echo Applying 002_dq11_merchandise_metrics
SQL
cat warehouse/migrations/002_dq11_merchandise_metrics.sql
cat <<'SQL'
\else
DO $guard$
BEGIN
    IF obj_description('retail_dw.v_active_transactions'::regclass, 'pg_class')
        IS DISTINCT FROM 'Migration 002_dq11_merchandise_metrics' THEN
        RAISE EXCEPTION 'Unexpected v_active_transactions. Inspect the database before retrying.';
    END IF;
END
$guard$;
\echo Recognized 002_dq11_merchandise_metrics
\endif
SQL
