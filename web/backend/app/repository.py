from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from pipeline.analytics.queries import (
    QueryContract, cancellation_metrics, countries, daily_sales_amounts,
    date_status, fetch, summary, top_products,
)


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
        date_rows = query_rows(connection, date_status(start_date, end_date_exclusive, include_amounts=False))
        daily_metrics = query_rows(
            connection,
            daily_sales_amounts(
                start_date,
                end_date_exclusive,
                stock_codes=stock_codes or None,
                country_names=country_names or None,
            ),
        )
        daily_by_date = {row["full_date"]: row for row in daily_metrics}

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
        processed_statuses = {"processed", "processed_empty", "processed_no_accepted"}
        reconciled_dates = []
        for item in date_rows:
            day = daily_by_date.get(item["full_date"])
            is_processed = item["processing_status"] in processed_statuses
            reconciled_dates.append({
                "event_date": item["full_date"],
                "status": item["processing_status"],
                # Row counts are warehouse-wide ingestion evidence, independent
                # of the optional analytics filters.
                "input_rows": item["input_rows"],
                "accepted_rows": item["accepted_rows"],
                "quarantined_rows": item["quarantined_rows"],
                # Amounts use the same date/product/country scope as KPIs.
                # A processed day with no matching rows is zero; an unprocessed
                # or out-of-source day remains unknown (null).
                "gross_sales_gbp": money(day["gross_sales_gbp"]) if day else (money(0) if is_processed else None),
                "cancellation_amount_gbp": money(day["cancellation_amount_gbp"]) if day else (money(0) if is_processed else None),
                "net_sales_gbp": money(day["net_sales_gbp"]) if day else (money(0) if is_processed else None),
            })
        date_rows = reconciled_dates
    return source, metrics, date_rows


def trend_data(
    connection: Any,
    *,
    start_date: date,
    end_date_exclusive: date,
    granularity: str,
    metric: str,
    stock_codes: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Build ordered daily/monthly points from PB10 date groups and batch state."""
    if granularity not in {"day", "month"}:
        raise ValueError("granularity must be day or month")
    if metric not in {"gross_sales_gbp", "net_sales_gbp"}:
        raise ValueError("metric must be gross_sales_gbp or net_sales_gbp")

    grouped = query_rows(connection, daily_sales_amounts(start_date, end_date_exclusive, stock_codes=stock_codes or None))
    statuses = query_rows(connection, date_status(start_date, end_date_exclusive, include_amounts=False))
    values = {item["full_date"]: item[metric] for item in grouped}
    daily: list[dict[str, Any]] = []
    for item in statuses:
        status = item["processing_status"]
        amount = None
        if status in {"processed", "processed_empty", "processed_no_accepted"}:
            amount = money(values.get(item["full_date"], Decimal("0")))
        daily.append({
            "period_start": item["full_date"],
            "status": status,
            "amount_gbp": amount,
            "processed_dates": int(status in {"processed", "processed_empty", "processed_no_accepted"}),
            "unprocessed_dates": int(status in {"not_processed", "outside_source"}),
        })
    if granularity == "day":
        return daily

    months: dict[date, list[dict[str, Any]]] = defaultdict(list)
    for item in daily:
        months[item["period_start"].replace(day=1)].append(item)

    monthly: list[dict[str, Any]] = []
    for period_start, points in sorted(months.items()):
        states = [point["status"] for point in points]
        processed_count = sum(point["processed_dates"] for point in points)
        unprocessed_count = sum(point["unprocessed_dates"] for point in points)
        amount = None
        if processed_count:
            total = sum((Decimal(point["amount_gbp"]) for point in points if point["amount_gbp"] is not None), Decimal("0"))
            amount = money(total)
        if unprocessed_count and processed_count:
            status = "partially_processed"
        elif unprocessed_count:
            status = "outside_source" if all(state == "outside_source" for state in states) else "not_processed"
        elif all(state == "processed_empty" for state in states):
            status = "processed_empty"
        elif all(state == "processed_no_accepted" for state in states):
            status = "processed_no_accepted"
        else:
            status = "processed"
        monthly.append({
            "period_start": period_start,
            "status": status,
            "amount_gbp": amount,
            "processed_dates": processed_count,
            "unprocessed_dates": unprocessed_count,
        })
    return monthly


def top_products_data(connection: Any, *, measure: str, start_date: date, end_date_exclusive: date, limit: int, stock_codes: list[str] | None = None) -> list[dict[str, Any]]:
    records = query_rows(connection, top_products(measure, start_date, end_date_exclusive, limit=limit, stock_codes=stock_codes or None))
    return [
        {
            "rank": index,
            "stock_code": item["stock_code"],
            "description": item["description"],
            "sale_units": item["sale_units"],
            "gross_sales_gbp": money(item["gross_sales_gbp"]),
        }
        for index, item in enumerate(records, start=1)
    ]


def countries_data(connection: Any, *, start_date: date, end_date_exclusive: date, limit: int = 100, stock_codes: list[str] | None = None) -> list[dict[str, Any]]:
    records = query_rows(connection, countries(start_date, end_date_exclusive, limit=limit, stock_codes=stock_codes or None))
    return [
        {
            "country_name": item["country_name"],
            "eligible_lines": item["eligible_lines"],
            "net_sales_gbp": money(item["net_sales_gbp"]),
        }
        for item in records
    ]


def cancellations_data(
    connection: Any, start_date: date, end_date: date, stock_codes: list[str] | None = None
) -> tuple[dict[str, Any], dict[str, int]]:
    rows = query_rows(connection, date_status(start_date, end_date, include_amounts=False))
    if not rows:
        raise LookupError("No active source snapshot is registered")
    coverage = Counter(row["processing_status"] for row in rows)

    metrics = query_rows(connection, cancellation_metrics(start_date, end_date, stock_codes=stock_codes or None))[0]
    for field in ("cancellation_signed_gbp", "cancellation_amount_gbp"):
        metrics[field] = money(metrics[field])
    share = metrics["cancellation_invoice_share_percent"]
    metrics["cancellation_invoice_share_percent"] = format(share, ".4f") if share is not None else None
    return metrics, dict(coverage)
