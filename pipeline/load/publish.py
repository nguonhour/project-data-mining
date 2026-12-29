"""Publish one verified PB06 window using the isolated PostgreSQL Compose service."""

import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
from time import perf_counter

from pipeline.load.artifacts import ARTIFACT_COLUMNS, validate

SQL = Path(__file__).with_name("sql")
ROOT = Path(__file__).resolve().parents[2]


class PublicationError(RuntimeError):
    pass


def sql(text, variables=None):
    args = ["bash", "infra/postgres/db.sh", "sql", "-Atq"]
    for name, value in (variables or {}).items():
        args.extend(("-v", f"{name}={value}"))
    result = subprocess.run(
        args, input="\\set VERBOSITY terse\n" + text, text=True, capture_output=True, cwd=ROOT,
    )
    if result.returncode:
        raise PublicationError(result.stderr.strip())
    return result.stdout.strip()


def initialize(attempt):
    source = attempt.snapshot
    sql((SQL / "initialize.sql").read_text(), {
        "snapshot": source["snapshot_id"], "url": source["source_url"],
        "filename": source["original_filename"], "bytes": source["file_size_bytes"],
        "acquired": source["acquisition_timestamp_utc"], "first": attempt.first, "last": attempt.end,
    })


def copy_payload(rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    for row in rows:
        # JSON escaping keeps embedded source newlines out of the COPY stream.
        payload = {key: row[key] for key in ARTIFACT_COLUMNS}
        writer.writerow([json.dumps(payload, default=str, ensure_ascii=True, allow_nan=False)])
    return "COPY pb08_payload FROM STDIN WITH (FORMAT csv);\n" + stream.getvalue() + "\\.\n"


def publish(attempt, run_id, *, fail_before_commit=False):
    return execute(attempt, run_id, (SQL / "publish.sql").read_text(), fail_before_commit)


def stage(attempt, run_id):
    """Write verified, attempt-owned staging without publishing facts."""
    return execute(attempt, run_id, """
        SELECT json_build_object('outcome','staged','attempt_id',attempt_id,'staged_rows',accepted_rows)
        FROM pb08_request;
        COMMIT;
        \\endif
    """, False)


def execute(attempt, run_id, operation, fail_before_commit):
    if not run_id.strip():
        raise ValueError("An operator run ID is required")
    m = attempt.manifest
    variables = {
        "snapshot": m["snapshot_id"], "batch": m["batch_id"], "attempt": m["attempt_id"],
        "rule": m["rule_version"], "run": run_id,
        "start": m["window_start_inclusive"][:10], "end": m["window_end_exclusive"][:10],
        "manifest_path": attempt.path.resolve(), "checksum": attempt.checksum,
        "report_path": (attempt.path.parent / "dq_report.json").resolve(),
        "input": m["input_rows"], "accepted": m["accepted_rows"],
        "quarantine": m["quarantined_rows"], "amount": attempt.amount, "dq11": attempt.dq11_rows,
        "unknown": attempt.unknown_review_rows,
        "fail_before_commit": "true" if fail_before_commit else "false",
    }
    request = (SQL / "request.sql").read_text()
    script = (request + "CREATE TEMP TABLE pb08_payload (payload jsonb) ON COMMIT DROP;\n"
              + copy_payload(attempt.rows) + (SQL / "reserve.sql").read_text()
              + (SQL / "stage.sql").read_text() + operation)
    start = perf_counter()
    try:
        result = sql(script, variables)
    except PublicationError as error:
        # The original psql session has exited and rolled back before logging.
        try:
            sql(request + (SQL / "failure.sql").read_text(), variables | {"error": str(error)[:1500]})
        except PublicationError as log_error:
            error.add_note(f"Failure control record could not be written: {log_error}")
        raise
    return json.loads(result) | {"transaction_seconds": round(perf_counter() - start, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "publish"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--manifest-sha256", required=True, help="Expected output manifest SHA-256")
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--partition-manifest", required=True, type=Path)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    if args.command == "publish" and not args.run_id:
        parser.error("--run-id is required for publish")
    try:
        start = perf_counter()
        attempt = validate(args.manifest, args.manifest_sha256, args.source_manifest, args.partition_manifest)
        validation_seconds = round(perf_counter() - start, 3)
        initialize(attempt)
        result = ({"outcome": "initialized", "snapshot_id": attempt.snapshot["snapshot_id"]}
                  if args.command == "init" else publish(attempt, args.run_id))
        print(json.dumps(result | {"validation_seconds": validation_seconds}, indent=2))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError, PublicationError) as error:
        parser.exit(1, f"PB08: {error}\n")


if __name__ == "__main__":
    main()
