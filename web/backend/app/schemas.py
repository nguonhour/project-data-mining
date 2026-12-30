from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
    input_rows: int = Field(description="Warehouse-wide batch input count; independent of analytics filters.")
    accepted_rows: int = Field(description="Warehouse-wide accepted count; independent of analytics filters.")
    quarantined_rows: int = Field(description="Warehouse-wide quarantine count; independent of analytics filters.")
    gross_sales_gbp: str | None = Field(description="DQ11-eligible gross sales using the selected date, product and country filters; null for unprocessed/out-of-source dates.")
    cancellation_amount_gbp: str | None = Field(description="DQ11-eligible cancellation magnitude using the selected analytics filters; null for unprocessed/out-of-source dates.")
    net_sales_gbp: str | None = Field(description="DQ11-eligible signed net sales using the selected analytics filters; null for unprocessed/out-of-source dates.")


class OverviewResponse(BaseModel):
    source: SourceMetadata
    filters: FilterScope
    metrics: OverviewMetrics
    date_processing: list[DateProcessing] | None


class TrendPoint(BaseModel):
    period_start: date
    status: Literal["processed", "processed_empty", "processed_no_accepted", "not_processed", "outside_source", "partially_processed"]
    amount_gbp: str | None
    processed_dates: int
    unprocessed_dates: int


class TrendResponse(BaseModel):
    metric: Literal["gross_sales_gbp", "net_sales_gbp"]
    granularity: Literal["day", "month"]
    currency: Literal["GBP"]
    start_date: date
    end_date_exclusive: date
    points: list[TrendPoint]


class ProductPoint(BaseModel):
    rank: int
    stock_code: str
    description: str | None
    sale_units: int
    gross_sales_gbp: str


class ProductsResponse(BaseModel):
    measure: Literal["units", "amount"]
    measure_label: str
    currency: Literal["GBP"]
    start_date: date
    end_date_exclusive: date
    products: list[ProductPoint]


class CountryPoint(BaseModel):
    country_name: str
    eligible_lines: int
    net_sales_gbp: str


class CountriesResponse(BaseModel):
    currency: Literal["GBP"]
    scope_label: Literal["customer_country"]
    start_date: date
    end_date_exclusive: date
    countries: list[CountryPoint]


class LivenessResponse(BaseModel):
    status: Literal["ok"]



class CancellationMetrics(BaseModel):
    cancellation_invoices: int
    eligible_invoices: int
    cancellation_signed_gbp: str
    cancellation_amount_gbp: str
    cancellation_invoice_share_percent: str | None


class CancellationCoverage(BaseModel):
    processed: int = 0
    processed_empty: int = 0
    processed_no_accepted: int = 0
    not_processed: int = 0
    outside_source: int = 0


class CancellationsResponse(BaseModel):
    currency: Literal["GBP"]
    start_date: date
    end_date_exclusive: date
    metrics: CancellationMetrics
    coverage: CancellationCoverage
