from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    pool_min_size: int = 1
    pool_max_size: int = 5
    pool_timeout_seconds: float = 2.0
    connect_timeout_seconds: int = 3
    statement_timeout_ms: int = 5_000

    @classmethod
    def from_environment(cls) -> "Settings":
        required = ("DB_USER", "DB_PASSWORD")
        missing = [key for key in required if not os.environ.get(key)]
        if missing:
            raise RuntimeError("Required database environment variables are not configured")
        return cls(
            db_host=os.environ.get("DB_HOST", "db"),
            db_port=int(os.environ.get("DB_PORT", "5432")),
            db_name=os.environ.get("DB_NAME", "retailinsight"),
            db_user=os.environ["DB_USER"],
            db_password=os.environ["DB_PASSWORD"],
            pool_min_size=int(os.environ.get("DB_POOL_MIN_SIZE", "1")),
            pool_max_size=int(os.environ.get("DB_POOL_MAX_SIZE", "5")),
            pool_timeout_seconds=float(os.environ.get("DB_POOL_TIMEOUT_SECONDS", "2")),
            connect_timeout_seconds=int(os.environ.get("DB_CONNECT_TIMEOUT_SECONDS", "3")),
            statement_timeout_ms=int(os.environ.get("DB_STATEMENT_TIMEOUT_MS", "5000")),
        )
