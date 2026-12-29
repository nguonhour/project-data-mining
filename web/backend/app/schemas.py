from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, str]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: Literal["ok", "ready"]
    database: Literal["not_checked", "ready"]


class FilterScope(BaseModel):
    start_date: date | None
    end_date_exclusive: date | None
    stock_codes: list[str]
    country_names: list[str]


class SourceMetadata(BaseModel):
    data_start_date: date
    data_end_date_exclusive: date
    latest_committed_event_date: date | None
    latest_committed_window_start: date | None
    committed_window_count: int


class OverviewMetrics(BaseModel):
    eligible_transaction_lines: int
    signed_amount_gbp: str
    gross_sales_gbp: str
    cancellation_amount_gbp: str
    net_sales_gbp: str
    qualifying_orders: int
    identified_customers: int
    unknown_customer_sale_lines: int
    cancellation_invoices: int
    dq11_review_lines: int
    dq11_unknown_lines: int


class DateProcessing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_date: date
    status: Literal[
        "processed",
        "processed_empty",
        "processed_no_accepted",
        "not_processed",
        "outside_source",
    ]
    input_rows: int
    accepted_rows: int
    quarantined_rows: int
    gross_sales_gbp: str | None
    cancellation_amount_gbp: str | None
    net_sales_gbp: str | None


class OverviewResponse(BaseModel):
    source: SourceMetadata
    filters: FilterScope
    metrics: OverviewMetrics
    date_processing: list[DateProcessing] | None


class LivenessResponse(BaseModel):
    status: Literal["ok"]

