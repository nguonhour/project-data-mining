#!/usr/bin/env python3
"""Create local API-only credentials and a read-only PostgreSQL role."""

from __future__ import annotations

import os
from pathlib import Path
import re
import secrets
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = Path(
    os.environ.get(
        "PB11_API_ENV_FILE",
        str(ROOT / "infra" / "backend" / ".env"),
    )
)
if not ENV_FILE.is_absolute():
    ENV_FILE = ROOT / ENV_FILE
CONTAINER = os.environ.get("PB11_POSTGRES_CONTAINER", "retailinsight-pb08-db-1")
PASSWORD_RE = re.compile(r"[A-Za-z0-9_-]{32,128}\Z")
ROLE_RE = re.compile(r"[a-z_][a-z0-9_]{0,62}\Z")
API_DB_ROLE = os.environ.get("PB11_API_DB_USER", "retailinsight_api")


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def write_env(path: Path, password: str, role: str) -> None:
    content = "\n".join(
        [
            "DB_HOST=db",
            "DB_PORT=5432",
            "DB_NAME=retailinsight",
            f"DB_USER={role}",
            f"DB_PASSWORD={password}",
            "DB_POOL_MIN_SIZE=1",
            "DB_POOL_MAX_SIZE=5",
            "DB_POOL_TIMEOUT_SECONDS=2",
            "DB_CONNECT_TIMEOUT_SECONDS=3",
            "DB_STATEMENT_TIMEOUT_MS=5000",
            "",
        ]
    )
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write(content)
    os.chmod(path, 0o600)


def provision_role(password: str, role: str) -> None:
    # token_urlsafe uses only characters safe for this psql variable literal.
    sql = f"""\\set api_password '{password}'
SELECT set_config('retailinsight.api_password', :'api_password', false) AS private_value \\gset
DO $pb11$
BEGIN
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = '{role}') THEN
    EXECUTE format('ALTER ROLE {role} WITH LOGIN PASSWORD %L', current_setting('retailinsight.api_password'));
  ELSE
    EXECUTE format('CREATE ROLE {role} WITH LOGIN PASSWORD %L', current_setting('retailinsight.api_password'));
  END IF;
  EXECUTE 'ALTER ROLE {role} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS';
  EXECUTE 'ALTER ROLE {role} SET default_transaction_read_only = on';
END
$pb11$;
GRANT CONNECT ON DATABASE retailinsight TO {role};
GRANT USAGE ON SCHEMA retail_dw, retail_control TO {role};
GRANT SELECT ON retail_dw.v_active_transactions, retail_dw.v_active_sales, retail_dw.v_daily_sales TO {role};
GRANT SELECT ON retail_control.source_snapshot, retail_control.etl_batch, retail_control.etl_attempt TO {role};
"""
    command = [
        "docker", "exec", "-i", CONTAINER, "sh", "-ec",
        'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -q -w -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
    ]
    try:
        subprocess.run(command, input=sql, text=True, check=True, capture_output=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        # Never print stderr or the SQL text: both contain authentication material.
        raise RuntimeError("Could not configure the read-only API role in the existing PostgreSQL container") from None


def main() -> int:
    if not ROLE_RE.fullmatch(API_DB_ROLE):
        print("API database role name is invalid.", file=sys.stderr)
        return 2
    values = read_env(ENV_FILE)
    password = values.get("DB_PASSWORD") or secrets.token_urlsafe(36)
    if not PASSWORD_RE.fullmatch(password):
        print("Existing API password has an unsupported format; remove the ignored local .env and rerun.", file=sys.stderr)
        return 2
    write_env(ENV_FILE, password, API_DB_ROLE)
    try:
        provision_role(password, API_DB_ROLE)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Read-only API database role configured in {ENV_FILE.relative_to(ROOT)}; credential value was not printed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
