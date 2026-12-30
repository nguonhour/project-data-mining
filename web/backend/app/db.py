from __future__ import annotations

from contextlib import contextmanager
import logging
from typing import Iterator

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool, PoolTimeout

from .config import Settings

logger = logging.getLogger(__name__)


def create_pool(settings: Settings) -> ConnectionPool:
    """Create a bounded, read-only pool. The database role is also SELECT-only."""
    conninfo = make_conninfo(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        connect_timeout=settings.connect_timeout_seconds,
        application_name="retailinsight_api",
        options=(
            f"-c default_transaction_read_only=on "
            f"-c statement_timeout={settings.statement_timeout_ms}"
        ),
    )
    return ConnectionPool(
        conninfo=conninfo,
        # A generic plan cannot account for the selectivity difference between
        # broad date ranges and product-filtered requests. Keep bound parameters
        # and allow PostgreSQL to plan each execution using their actual values.
        kwargs={"prepare_threshold": None},
        min_size=settings.pool_min_size,
        max_size=settings.pool_max_size,
        timeout=settings.pool_timeout_seconds,
        open=False,
    )


@contextmanager
def read_connection(pool: ConnectionPool) -> Iterator[psycopg.Connection]:
    try:
        with pool.connection() as connection:
            with connection.transaction():
                connection.execute("SET TRANSACTION READ ONLY")
                yield connection
    except (psycopg.Error, PoolTimeout) as exc:
        # Keep database errors and connection details out of API responses/logs.
        logger.warning("read-only database operation unavailable (%s)", type(exc).__name__)
        raise
