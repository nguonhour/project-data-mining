from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
import logging
import re
from typing import Iterator

import psycopg
from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool, PoolTimeout

from .config import Settings
from .db import create_pool, read_connection
from .repository import cancellations_data, countries_data, overview_data, top_products_data, trend_data
from .schemas import (
    ErrorResponse,
    FilterScope,
    HealthResponse,
    LivenessResponse,
    OverviewMetrics,
    OverviewResponse,
    SourceMetadata,
    TrendResponse,
    ProductsResponse,
    CountriesResponse,
    CancellationsResponse,
)

logger = logging.getLogger(__name__)
SAFE_FILTER = re.compile(r"[^\x00-\x1f]{1,100}\Z")


class ApiFailure(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def create_app(pool_override: ConnectionPool | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> Iterator[None]:
        owns_pool = pool_override is None
        pool = pool_override
        if pool is None:
            pool = create_pool(Settings.from_environment())
            pool.open(wait=False)
        application.state.db_pool = pool
        try:
            yield
        finally:
            if owns_pool:
                pool.close()

    application = FastAPI(
        title="RetailInsight Analytics API",
        version="1.0.0",
        description=(
            "Read-only overview analytics over the active, committed RetailInsight "
            "snapshot. Monetary values are four-place decimal strings in GBP."
        ),
        lifespan=lifespan,
    )

    @application.exception_handler(ApiFailure)
    async def api_failure_handler(_: Request, exc: ApiFailure) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_failure_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"field": ".".join(str(part) for part in error.get("loc", ())), "message": error["msg"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "invalid_request",
                    "message": "One or more query parameters are invalid.",
                    "details": details,
                }
            },
        )

    def database_pool(request: Request) -> ConnectionPool:
        return request.app.state.db_pool

    def database_connection(pool: ConnectionPool = Depends(database_pool)) -> Iterator[psycopg.Connection]:
        try:
            with read_connection(pool) as connection:
                yield connection
        except (psycopg.Error, PoolTimeout) as exc:
            logger.warning("analytical database unavailable (%s)", type(exc).__name__)
            raise ApiFailure(503, "database_unavailable", "Analytical data is temporarily unavailable.") from None

    @application.get("/", include_in_schema=False)
    def root() -> JSONResponse:
        return JSONResponse({"service": "retailinsight-analytics-api", "docs": "/docs"})

    @application.get("/api/v1/health/live", response_model=LivenessResponse, tags=["health"])
    def liveness() -> LivenessResponse:
        return LivenessResponse(status="ok")

    @application.get(
        "/api/v1/health/ready",
        response_model=HealthResponse,
        responses={503: {"model": ErrorResponse}},
        tags=["health"],
    )
    @application.get(
        "/api/v1/health",
        response_model=HealthResponse,
        responses={503: {"model": ErrorResponse}},
        tags=["health"],
    )
    def readiness(connection: psycopg.Connection = Depends(database_connection)) -> HealthResponse:
        connection.execute("SELECT 1 FROM retail_dw.v_active_transactions LIMIT 1").fetchone()
        return HealthResponse(status="ready", database="ready")

    @application.get(
        "/api/v1/analytics/overview",
        response_model=OverviewResponse,
        responses={
            422: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
        tags=["analytics"],
        summary="Sales, orders and identified-customer overview",
    )
    def overview(
        connection: psycopg.Connection = Depends(database_connection),
        start_date: date | None = Query(default=None, description="Inclusive event date (YYYY-MM-DD)."),
        end_date: date | None = Query(default=None, description="Exclusive event date (YYYY-MM-DD)."),
        stock_code: list[str] | None = Query(default=None, description="Exact product code; repeat to select multiple."),
        country: list[str] | None = Query(default=None, description="Exact customer-country label; repeat to select multiple."),
    ) -> OverviewResponse:
        if (start_date is None) != (end_date is None):
            raise ApiFailure(422, "invalid_date_range", "Supply both start_date and end_date, or neither.")
        if start_date is not None and end_date is not None and start_date >= end_date:
            raise ApiFailure(422, "invalid_date_range", "start_date must be earlier than the exclusive end_date.")

        product_values = _normalize_filters(stock_code, "stock_code", 64)
        country_values = _normalize_filters(country, "country", 100)
        try:
            source, metrics, date_processing = overview_data(
                connection,
                start_date=start_date,
                end_date_exclusive=end_date,
                stock_codes=product_values,
                country_names=country_values,
            )
        except LookupError:
            raise ApiFailure(503, "source_unavailable", "No active analytical source is available.") from None

        return OverviewResponse(
            source=SourceMetadata(**source),
            filters=FilterScope(
                start_date=start_date,
                end_date_exclusive=end_date,
                stock_codes=product_values,
                country_names=country_values,
            ),
            metrics=OverviewMetrics(**metrics),
            date_processing=date_processing,
        )

    def validate_range(start_date: date, end_date_exclusive: date) -> None:
        if start_date >= end_date_exclusive:
            raise ApiFailure(422, "invalid_date_range", "start_date must be earlier than the exclusive end_date.")
        if (end_date_exclusive - start_date).days > 740:
            raise ApiFailure(422, "date_range_too_large", "The selected date range cannot exceed 740 days.")

    @application.get("/api/v1/analytics/sales-trend", response_model=TrendResponse, responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}, tags=["analytics"], summary="Daily or monthly committed sales trend")
    def sales_trend(
        start_date: date = Query(description="Inclusive event date (YYYY-MM-DD)."),
        end_date: date = Query(alias="end_date", description="Exclusive event date (YYYY-MM-DD)."),
        granularity: str = Query(default="day", pattern="^(day|month)$"),
        metric: str = Query(default="net_sales_gbp", pattern="^(gross_sales_gbp|net_sales_gbp)$"),
        stock_code: list[str] | None = Query(default=None),
        connection: psycopg.Connection = Depends(database_connection),
    ) -> TrendResponse:
        validate_range(start_date, end_date)
        product_values = _normalize_filters(stock_code, "stock_code", 64)
        points = trend_data(connection, start_date=start_date, end_date_exclusive=end_date, granularity=granularity, metric=metric, stock_codes=product_values)
        return TrendResponse(metric=metric, granularity=granularity, currency="GBP", start_date=start_date, end_date_exclusive=end_date, points=points)

    @application.get("/api/v1/analytics/top-products", response_model=ProductsResponse, responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}, tags=["analytics"], summary="Rank products by sale units or gross sales")
    def products(
        start_date: date = Query(description="Inclusive event date (YYYY-MM-DD)."),
        end_date: date = Query(alias="end_date", description="Exclusive event date (YYYY-MM-DD)."),
        measure: str = Query(default="units", pattern="^(units|amount)$"),
        limit: int = Query(default=10, ge=1, le=50),
        stock_code: list[str] | None = Query(default=None),
        connection: psycopg.Connection = Depends(database_connection),
    ) -> ProductsResponse:
        validate_range(start_date, end_date)
        product_values = _normalize_filters(stock_code, "stock_code", 64)
        records = top_products_data(connection, measure=measure, start_date=start_date, end_date_exclusive=end_date, limit=limit, stock_codes=product_values)
        label = "Sale units" if measure == "units" else "Gross sales (GBP)"
        return ProductsResponse(measure=measure, measure_label=label, currency="GBP", start_date=start_date, end_date_exclusive=end_date, products=records)

    @application.get("/api/v1/analytics/countries", response_model=CountriesResponse, responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}, tags=["analytics"], summary="Net sales by customer country")
    def country_analytics(
        start_date: date = Query(description="Inclusive event date (YYYY-MM-DD)."),
        end_date: date = Query(alias="end_date", description="Exclusive event date (YYYY-MM-DD)."),
        limit: int = Query(default=100, ge=1, le=100),
        stock_code: list[str] | None = Query(default=None),
        connection: psycopg.Connection = Depends(database_connection),
    ) -> CountriesResponse:
        validate_range(start_date, end_date)
        product_values = _normalize_filters(stock_code, "stock_code", 64)
        records = countries_data(connection, start_date=start_date, end_date_exclusive=end_date, limit=limit, stock_codes=product_values)
        return CountriesResponse(currency="GBP", scope_label="customer_country", start_date=start_date, end_date_exclusive=end_date, countries=records)

    @application.get(
        "/api/v1/analytics/cancellations",
        response_model=CancellationsResponse,
        responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
        tags=["analytics"],
        summary="Cancellation count, amount and invoice share",
        description=(
            "Share is the distinct validated cancellation invoice count divided by "
            "distinct invoice IDs across validated sales and cancellations in the same "
            "date range. Both counts require DQ11 clearance. The share is null when "
            "there are no eligible invoice IDs."
        ),
    )
    def cancellations(
        start_date: date = Query(description="Inclusive event date (YYYY-MM-DD)."),
        end_date: date = Query(description="Exclusive event date (YYYY-MM-DD)."),
        stock_code: list[str] | None = Query(default=None),
        connection: psycopg.Connection = Depends(database_connection),
    ) -> CancellationsResponse:
        validate_range(start_date, end_date)
        # Keep date coverage and metrics on one committed warehouse snapshot.
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        try:
            metrics, coverage = cancellations_data(connection, start_date, end_date, _normalize_filters(stock_code, "stock_code", 64))
        except LookupError:
            raise ApiFailure(503, "source_unavailable", "No active analytical source is available.") from None
        return CancellationsResponse(
            currency="GBP", start_date=start_date, end_date_exclusive=end_date,
            metrics=metrics, coverage=coverage,
        )

    return application


def _normalize_filters(values: list[str] | None, label: str, max_length: int) -> list[str]:
    if values is None:
        return []
    normalized = []
    for value in values:
        item = value.strip()
        if not item or len(item) > max_length or not SAFE_FILTER.fullmatch(item):
            raise ApiFailure(422, "invalid_filter", f"Each {label} filter must contain 1 to {max_length} printable characters.")
        normalized.append(item)
    return sorted(set(normalized))


app = create_app()
