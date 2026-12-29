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
from .repository import overview_data
from .schemas import (
    ErrorResponse,
    FilterScope,
    HealthResponse,
    LivenessResponse,
    OverviewMetrics,
    OverviewResponse,
    SourceMetadata,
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
