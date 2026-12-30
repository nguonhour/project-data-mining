"""Read-only analytical query contracts over the active committed snapshot.

These functions use the common DB-API named-parameter format accepted by
psycopg. They intentionally return aggregates only; customer IDs and line-level
records are not returned to API clients.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol


class Cursor(Protocol):
    description: Any

    def execute(self, operation: str, parameters: dict[str, Any]) -> Any: ...

    def fetchall(self) -> list[tuple[Any, ...]]: ...


@dataclass(frozen=True)
class QueryContract:
    name: str
    sql: str
    parameters: dict[str, Any]


def _validate_scope(
    start_date: date | None,
    end_date_exclusive: date | None,
    stock_codes: tuple[str, ...] | list[str] | None,
    country_names: tuple[str, ...] | list[str] | None,
) -> dict[str, Any]:
    if (start_date is None) != (end_date_exclusive is None):
        raise ValueError("start_date and end_date_exclusive must be supplied together")
    if start_date is not None and start_date >= end_date_exclusive:
        raise ValueError("date range must be non-empty and half-open [start, end)")
    for label, values in (("stock_codes", stock_codes), ("country_names", country_names)):
        if values is not None and any(not isinstance(value, str) for value in values):
            raise TypeError(f"{label} must contain only strings")
    return {
        "start_date": start_date,
        "end_date_exclusive": end_date_exclusive,
        "stock_codes": list(stock_codes) if stock_codes is not None else None,
        "country_names": list(country_names) if country_names is not None else None,
    }


_SCOPED_ROWS = """
WITH scoped AS (
    SELECT t.*
    FROM retail_dw.v_active_transactions AS t
    WHERE (%(start_date)s::date IS NULL OR t.full_date >= %(start_date)s::date)
      AND (%(end_date_exclusive)s::date IS NULL OR t.full_date < %(end_date_exclusive)s::date)
      AND (%(stock_codes)s::text[] IS NULL OR t.stock_code = ANY(%(stock_codes)s::text[]))
      AND (%(country_names)s::text[] IS NULL OR t.country_name = ANY(%(country_names)s::text[]))
)
"""


def summary(
    start_date: date | None = None,
    end_date_exclusive: date | None = None,
    *,
    stock_codes: tuple[str, ...] | list[str] | None = None,
    country_names: tuple[str, ...] | list[str] | None = None,
) -> QueryContract:
    """Return one KPI row for an optional half-open date/product/country scope."""
    sql = _SCOPED_ROWS + """
SELECT
    COUNT(*) FILTER (WHERE dq11_review_status = 'clear')::bigint AS eligible_lines,
    COUNT(*) FILTER (WHERE dq11_review_status = 'unresolved')::bigint AS dq11_review_lines,
    COUNT(*) FILTER (WHERE dq11_review_status = 'unknown')::bigint AS dq11_unknown_lines,
    COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear'), 0)::numeric(38,4)
        AS signed_amount_gbp,
    COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale'), 0)::numeric(38,4)
        AS gross_sales_gbp,
    COALESCE(-SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'cancellation'), 0)::numeric(38,4)
        AS cancellation_amount_gbp,
    COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear' AND record_status IN ('sale','cancellation')), 0)::numeric(38,4)
        AS net_sales_gbp,
    COUNT(DISTINCT invoice_no) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale')::bigint
        AS qualifying_orders,
    COUNT(DISTINCT customer_key) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale' AND customer_key <> 0)::bigint
        AS identified_customers,
    COUNT(DISTINCT invoice_no) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'cancellation')::bigint
        AS cancellation_invoices,
    COUNT(*) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale' AND customer_key = 0)::bigint
        AS unknown_customer_sale_lines
FROM scoped
"""
    return QueryContract("summary", sql, _validate_scope(start_date, end_date_exclusive, stock_codes, country_names))


_DIMENSIONS = {
    "date": ("full_date", "full_date"),
    "product": ("stock_code, description", "stock_code, description"),
    "country": ("country_name", "country_name"),
}


def by_dimension(
    dimension: str,
    start_date: date | None = None,
    end_date_exclusive: date | None = None,
    *,
    stock_codes: tuple[str, ...] | list[str] | None = None,
    country_names: tuple[str, ...] | list[str] | None = None,
) -> QueryContract:
    """Group eligible rows by date, product or country with stable ordering."""
    if dimension not in _DIMENSIONS:
        raise ValueError(f"unsupported dimension {dimension!r}; use date, product or country")
    select, group = _DIMENSIONS[dimension]
    order = "full_date" if dimension == "date" else "stock_code" if dimension == "product" else "country_name"
    sql = _SCOPED_ROWS + f"""
SELECT {select},
       COUNT(*) FILTER (WHERE dq11_review_status = 'clear')::bigint AS eligible_lines,
       COALESCE(SUM(quantity) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale'), 0)::bigint AS sale_units,
       COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear'), 0)::numeric(38,4) AS signed_amount_gbp,
       COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale'), 0)::numeric(38,4) AS gross_sales_gbp,
       COALESCE(-SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'cancellation'), 0)::numeric(38,4) AS cancellation_amount_gbp,
       COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status = 'clear' AND record_status IN ('sale','cancellation')), 0)::numeric(38,4) AS net_sales_gbp,
       COUNT(DISTINCT invoice_no) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale')::bigint AS qualifying_orders,
       COUNT(DISTINCT customer_key) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'sale' AND customer_key <> 0)::bigint AS identified_customers,
       COUNT(DISTINCT invoice_no) FILTER (WHERE dq11_review_status = 'clear' AND record_status = 'cancellation')::bigint AS cancellation_invoices
FROM scoped
GROUP BY {group}
{f"HAVING COUNT(*) FILTER (WHERE dq11_review_status = 'clear') > 0" if dimension != "date" else ""}
ORDER BY {order}
"""
    return QueryContract(
        f"by_{dimension}",
        sql,
        _validate_scope(start_date, end_date_exclusive, stock_codes, country_names),
    )


def daily_sales_amounts(
    start_date: date,
    end_date_exclusive: date,
    *,
    stock_codes: tuple[str, ...] | list[str] | None = None,
    country_names: tuple[str, ...] | list[str] | None = None,
) -> QueryContract:
    """Return only the monetary fields needed for Overview and Sales Trend."""
    sql = _SCOPED_ROWS + """
SELECT full_date,
       COALESCE(SUM(sales_amount) FILTER (WHERE record_status = 'sale'), 0)::numeric(38,4) AS gross_sales_gbp,
       COALESCE(-SUM(sales_amount) FILTER (WHERE record_status = 'cancellation'), 0)::numeric(38,4) AS cancellation_amount_gbp,
       COALESCE(SUM(sales_amount) FILTER (WHERE record_status IN ('sale','cancellation')), 0)::numeric(38,4) AS net_sales_gbp
FROM scoped
WHERE dq11_review_status = 'clear'
GROUP BY full_date
ORDER BY full_date
"""
    return QueryContract(
        "daily_sales_amounts", sql,
        _validate_scope(start_date, end_date_exclusive, stock_codes, country_names),
    )


def date_status(
    start_date: date, end_date_exclusive: date, *, include_amounts: bool = True,
) -> QueryContract:
    """Classify each date as processed, processed empty, rejected-only, or not processed."""
    scope = _validate_scope(start_date, end_date_exclusive, None, None)
    amounts = """
       , dly.gross_sales_gbp, dly.cancellation_amount_gbp, dly.net_sales_gbp
""" if include_amounts else ""
    daily_join = "LEFT JOIN retail_dw.v_daily_sales dly ON dly.full_date = d.full_date" if include_amounts else ""
    sql = f"""
WITH active_source AS (
    SELECT snapshot_id, first_event_date, end_event_date
    FROM retail_control.source_snapshot
    WHERE is_active
), requested_dates AS (
    SELECT generated_date::date AS full_date
    FROM active_source s
    CROSS JOIN LATERAL generate_series(
        %(start_date)s::date,
        %(end_date_exclusive)s::date - 1,
        interval '1 day'
    ) AS generated(generated_date)
), committed AS (
    SELECT b.snapshot_id, b.window_start AS full_date,
           a.input_rows, a.accepted_rows, a.quarantined_rows
    FROM retail_control.etl_batch b
    JOIN retail_control.source_snapshot s
      ON s.snapshot_id = b.snapshot_id AND s.is_active
    JOIN retail_control.etl_attempt a
      ON a.attempt_id = b.committed_attempt_id AND a.batch_id = b.batch_id
    WHERE b.state = 'COMMITTED'
)
SELECT d.full_date,
       CASE
         WHEN d.full_date < s.first_event_date OR d.full_date >= s.end_event_date THEN 'outside_source'
         WHEN c.full_date IS NULL THEN 'not_processed'
         WHEN COALESCE(c.accepted_rows, 0) > 0 THEN 'processed'
         WHEN COALESCE(c.input_rows, 0) = 0 THEN 'processed_empty'
         ELSE 'processed_no_accepted'
       END AS processing_status,
       COALESCE(c.input_rows, 0)::bigint AS input_rows,
       COALESCE(c.accepted_rows, 0)::bigint AS accepted_rows,
       COALESCE(c.quarantined_rows, 0)::bigint AS quarantined_rows
       {amounts}
FROM requested_dates d
CROSS JOIN active_source s
LEFT JOIN committed c ON c.snapshot_id = s.snapshot_id AND c.full_date = d.full_date
{daily_join}
ORDER BY d.full_date
"""
    return QueryContract("date_status", sql, scope)


def cancellation_metrics(
    start_date: date, end_date_exclusive: date, *,
    stock_codes: tuple[str, ...] | list[str] | None = None,
) -> QueryContract:
    """Aggregate eligible cancellation events and their same-scope invoice share."""
    sql = _SCOPED_ROWS + """
, totals AS (
    SELECT COUNT(DISTINCT invoice_no) FILTER (
               WHERE record_status = 'cancellation'
           ) AS cancellation_invoices,
           COUNT(DISTINCT invoice_no) AS eligible_invoices,
           COALESCE(SUM(sales_amount) FILTER (
               WHERE record_status = 'cancellation'
           ), 0)::numeric(38,4) AS cancellation_signed_gbp
    FROM scoped
    WHERE dq11_review_status = 'clear'
      AND record_status IN ('sale', 'cancellation')
)
SELECT cancellation_invoices, eligible_invoices, cancellation_signed_gbp,
       -cancellation_signed_gbp AS cancellation_amount_gbp,
       ROUND(100 * cancellation_invoices::numeric / NULLIF(eligible_invoices, 0), 4)
           AS cancellation_invoice_share_percent
FROM totals
"""
    return QueryContract(
        "cancellation_metrics", sql,
        _validate_scope(start_date, end_date_exclusive, stock_codes, None),
    )


def top_products(
    measure: str,
    start_date: date,
    end_date_exclusive: date,
    *,
    limit: int = 10,
    stock_codes: tuple[str, ...] | list[str] | None = None,
) -> QueryContract:
    """Rank DQ11-clear products by sale units or gross sale amount.

    Ties use stock code then description in ascending order so repeated calls
    return the same order. The SQL result is bounded by ``limit``.
    """
    if measure not in {"units", "amount"}:
        raise ValueError("measure must be 'units' or 'amount'")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    parameters = _validate_scope(start_date, end_date_exclusive, stock_codes, None)
    parameters["limit"] = limit
    order_metric = "sale_units" if measure == "units" else "gross_sales_gbp"
    sql = _SCOPED_ROWS + f"""
SELECT stock_code, description,
       COALESCE(SUM(quantity) FILTER (
           WHERE dq11_review_status = 'clear' AND record_status = 'sale'
       ), 0)::bigint AS sale_units,
       COALESCE(SUM(sales_amount) FILTER (
           WHERE dq11_review_status = 'clear' AND record_status = 'sale'
       ), 0)::numeric(38,4) AS gross_sales_gbp
FROM scoped
GROUP BY stock_code, description
HAVING COUNT(*) FILTER (
    WHERE dq11_review_status = 'clear' AND record_status = 'sale'
) > 0
ORDER BY {order_metric} DESC, stock_code ASC, description ASC
LIMIT %(limit)s
"""
    return QueryContract("top_products", sql, parameters)


def countries(
    start_date: date,
    end_date_exclusive: date,
    *,
    limit: int = 100,
    stock_codes: tuple[str, ...] | list[str] | None = None,
) -> QueryContract:
    """Return DQ11-clear net merchandise sales by customer-country label."""
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    parameters = _validate_scope(start_date, end_date_exclusive, stock_codes, None)
    parameters["limit"] = limit
    sql = _SCOPED_ROWS + """
SELECT country_name,
       COUNT(*) FILTER (WHERE dq11_review_status = 'clear')::bigint AS eligible_lines,
       COALESCE(SUM(sales_amount) FILTER (
           WHERE dq11_review_status = 'clear' AND record_status IN ('sale','cancellation')
       ), 0)::numeric(38,4) AS net_sales_gbp
FROM scoped
GROUP BY country_name
HAVING COUNT(*) FILTER (WHERE dq11_review_status = 'clear') > 0
ORDER BY net_sales_gbp DESC, country_name ASC
LIMIT %(limit)s
"""
    return QueryContract("countries", sql, parameters)


def fetch(cursor: Cursor, contract: QueryContract) -> list[dict[str, Any]]:
    """Execute a query contract with its bound parameters and return named rows."""
    cursor.execute(contract.sql, contract.parameters)
    names = [column.name if hasattr(column, "name") else column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
