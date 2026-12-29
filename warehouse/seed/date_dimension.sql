-- Include empty replay days in the same half-open historical range.
WITH bounds AS (
    SELECT :'start_date'::date AS start_date, :'end_date'::date AS end_date
), days AS (
    SELECT start_date + day_offset AS full_date
    FROM bounds
    CROSS JOIN LATERAL generate_series(0, end_date - start_date - 1) AS days(day_offset)
)
INSERT INTO retail_dw.dim_date (date_key, full_date)
SELECT to_char(full_date, 'YYYYMMDD')::integer, full_date
FROM days
ON CONFLICT (full_date) DO NOTHING;
