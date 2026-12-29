#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
compose=(docker compose --env-file "${PB07_ENV_FILE:-infra/postgres/.env}" -f infra/postgres/compose.yaml)
if [[ -n "${PB07_PROJECT:-}" ]]; then
    compose+=(-p "$PB07_PROJECT")
fi

sql() {
    "${compose[@]}" exec -T db sh -ec '
        export PGPASSWORD="$POSTGRES_PASSWORD"
        exec psql -X -w -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"
    ' sh "$@"
}

case "${1:-}" in
    up) "${compose[@]}" up -d --wait db ;;
    status) "${compose[@]}" ps db ;;
    down) "${compose[@]}" down ;;
    recreate) "${compose[@]}" up -d --wait --force-recreate db ;;
    architecture) "${compose[@]}" exec -T db uname -m ;;
    migrate)
        bash infra/postgres/migrations.sh | sql
        ;;
    seed-dates)
        sql -v start_date="${2:?Supply inclusive start date}" -v end_date="${3:?Supply exclusive end date}" \
            < warehouse/seed/date_dimension.sql
        ;;
    sql) shift; sql "$@" ;;
    *) echo "Usage: $0 {up|status|down|recreate|architecture|migrate|seed-dates START END|sql [PSQL_ARGS]}" >&2; exit 2 ;;
esac
