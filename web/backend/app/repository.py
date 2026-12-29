from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pipeline.analytics.queries import QueryContract, date_status, fetch, summary


SOURCE_METADATA_SQL = """
SELECT s.first_event_date AS data_start_date,
       s.end_event_date AS data_end_date_exclusive,
       (SELECT MAX(t.full_date) FROM retail_dw.v_active_transactions t) AS latest_committed_event_date,
       (SELECT MAX(b.window_start)
          FROM retail_control.etl_batch b
         WHERE b.snapshot_id = s.snapshot_id AND b.state = 'COMMITTED') AS latest_committed_window_start,
       (SELECT COUNT(*)::bigint
          FROM retail_control.etl_batch b
         WHERE b.snapshot_id = s.snapshot_id AND b.state = 'COMMITTED') AS committed_window_count
FROM retail_control.source_snapshot s
WHERE s.is_active
"""


def money(value: Any) -> str:
    """Serialize exact PostgreSQL numeric values as canonical four-place GBP strings."""
    if value is None:
        value = Decimal("0")
    if not isinstance(value, Decimal):
        value = Decimal(value)
    return format(value, ".4f")


def one(connection: Any, sql: str, parameters: dict[str, Any] | None = None) -> dict[str, Any] | None:
    with connection.cursor() as cursor:
        cursor.execute(sql, parameters or {})
        names = [column.name if hasattr(column, "name") else column[0] for column in cursor.description]
        row = cursor.fetchone()
    return dict(zip(names, row, strict=True)) if row is not None else None


def query_rows(connection: Any, contract: QueryContract) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        return fetch(cursor, contract)


def overview_data(
    connection: Any,
    *,
    start_date: date | None,
    end_date_exclusive: date | None,
    stock_codes: list[str],
    country_names: list[str],
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]] | None]:
    source = one(connection, SOURCE_METADATA_SQL)
    if source is None:
        raise LookupError("No active source snapshot is registered")

    summary_rows = query_rows(
        connection,
        summary(
            start_date,
            end_date_exclusive,
            stock_codes=stock_codes or None,
            country_names=country_names or None,
        ),
    )
    metrics = summary_rows[0]
    date_rows = None
    if start_date is not None and end_date_exclusive is not None:
        date_rows = query_rows(connection, date_status(start_date, end_date_exclusive))

    metrics = {
        "eligible_transaction_lines": metrics["eligible_lines"],
        "signed_amount_gbp": money(metrics["signed_amount_gbp"]),
        "gross_sales_gbp": money(metrics["gross_sales_gbp"]),
        "cancellation_amount_gbp": money(metrics["cancellation_amount_gbp"]),
        "net_sales_gbp": money(metrics["net_sales_gbp"]),
        "qualifying_orders": metrics["qualifying_orders"],
        "identified_customers": metrics["identified_customers"],
        "unknown_customer_sale_lines": metrics["unknown_customer_sale_lines"],
        "cancellation_invoices": metrics["cancellation_invoices"],
        "dq11_review_lines": metrics["dq11_review_lines"],
        "dq11_unknown_lines": metrics["dq11_unknown_lines"],
    }
    if date_rows is not None:
        date_rows = [
            {
                "event_date": item["full_date"],
                "status": item["processing_status"],
                "input_rows": item["input_rows"],
                "accepted_rows": item["accepted_rows"],
                "quarantined_rows": item["quarantined_rows"],
                "gross_sales_gbp": money(item["gross_sales_gbp"]) if item["gross_sales_gbp"] is not None else None,
                "cancellation_amount_gbp": money(item["cancellation_amount_gbp"]) if item["cancellation_amount_gbp"] is not None else None,
                "net_sales_gbp": money(item["net_sales_gbp"]) if item["net_sales_gbp"] is not None else None,
            }
            for item in date_rows
        ]
    return source, metrics, date_rows
