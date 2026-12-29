"""Transform one immutable daily Parquet window into attempt-scoped outputs."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import shutil
import os
import sys
from time import perf_counter
from uuid import UUID, uuid4

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

# Spark workers must use the same Python minor version as the driver. macOS
# hosts may have a newer system Python on PATH than this isolated environment.
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

RULE_VERSION = "pb06-v1.2.0"
DQ11_REVIEW = "DQ11_PRODUCT_CODE_REVIEW"
SNAPSHOT_ID = "bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980"
SOURCE_ROOT = Path("data/staged") / SNAPSHOT_ID
PARTITION_ROOT = SOURCE_ROOT / "event_partitions"
ATTEMPT_ROOT = Path("data/attempts")

SOURCE_COLUMNS = [
    "row_id", "snapshot_id", "source_sheet", "source_row_number", "invoice_no",
    "stock_code", "description", "quantity", "invoice_date", "unit_price",
    "customer_id", "country", "source_values_json",
]
BUSINESS_COLUMNS = [
    "invoice_no", "stock_code", "description", "quantity", "invoice_date",
    "unit_price", "customer_id", "country",
]
WAREHOUSE_COLUMNS = [
    "attempt_id", "batch_id", "snapshot_id", "row_id", "source_sheet",
    "source_row_number", "invoice_no", "stock_code", "description", "customer_id",
    "country_name", "invoice_date", "quantity", "unit_price", "sales_amount",
    "is_cancellation", "record_status", "dq_reason",
]


def batch_identity(snapshot_id: str, day: date) -> tuple[str, str, str]:
    start = datetime.combine(day, datetime.min.time()).isoformat()
    end = datetime.combine(day + timedelta(days=1), datetime.min.time()).isoformat()
    payload = json.dumps([snapshot_id, start, end], separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest(), start, end


def invalid_date_batch_identity(snapshot_id: str) -> str:
    payload = json.dumps([snapshot_id, "invalid_date"], separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def verify_snapshot_partition_reconciliation(manifest: dict) -> dict:
    dated_rows = sum(int(rows) for rows in manifest["dated_partitions"].values())
    invalid_rows = int(manifest["invalid_date_row_count"])
    partitioned_rows = dated_rows + invalid_rows
    if partitioned_rows != int(manifest["source_row_count"]):
        raise ValueError("DQ12 PB05 snapshot partitions do not reconcile to source row count")
    return {
        "source_row_count": int(manifest["source_row_count"]),
        "dated_partition_row_count": dated_rows,
        "invalid_date_row_count": invalid_rows,
        "partitioned_row_count": partitioned_rows,
    }


def verify_invalid_date_files(manifest: dict, root: Path = PARTITION_ROOT) -> tuple[list[dict], list[Path]]:
    entries = [entry for entry in manifest["files"] if entry["event_date"] is None]
    paths = [root / entry["path"] for entry in entries]
    actual = sorted((root / "invalid_date").glob("*.parquet"))
    expected = int(manifest["invalid_date_row_count"])
    if sorted(paths) != actual or sum(entry["row_count"] for entry in entries) != expected:
        raise ValueError("Invalid-date files/count differ from PB05 partition manifest")
    for path, entry in zip(paths, entries):
        if path.stat().st_size != entry["file_size_bytes"]:
            raise ValueError(f"Invalid-date file size differs from PB05 manifest: {path}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                raise ValueError(f"Invalid-date file checksum differs from PB05 manifest: {path}")
    return entries, paths


def verify_day_files(day: date, manifest: dict, expected_rows: int, root: Path = PARTITION_ROOT) -> list[Path]:
    entries = [entry for entry in manifest["files"] if entry["event_date"] == day.isoformat()]
    paths = [root / entry["path"] for entry in entries]
    actual = sorted((root / f"event_date={day.isoformat()}").glob("*.parquet"))
    if sorted(paths) != actual or sum(entry["row_count"] for entry in entries) != expected_rows:
        raise ValueError(f"Partition files/count differ from PB05 manifest for {day}")
    for path, entry in zip(paths, entries):
        if path.stat().st_size != entry["file_size_bytes"]:
            raise ValueError(f"Partition file size differs from PB05 manifest: {path}")
        with path.open("rb") as stream:
            actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual_hash != entry["sha256"]:
            raise ValueError(f"Partition checksum differs from PB05 manifest: {path}")
    return paths


def input_for_day(spark: SparkSession, day: date, paths: list[Path], expected_rows: int, root: Path = PARTITION_ROOT) -> DataFrame:
    if expected_rows:
        if not paths:
            raise ValueError(f"Partition manifest lists rows but files are absent for {day}")
        source = spark.read.parquet(*[str(item) for item in paths])
    else:
        # Get the canonical type contract from a small metadata file, without scanning it.
        metadata_file = next(root.glob("event_date=*/part-*.parquet"))
        source = spark.read.parquet(str(metadata_file)).limit(0)
    missing = sorted(set(SOURCE_COLUMNS) - set(source.columns))
    if missing:
        raise ValueError(f"Unexpected staged schema, missing columns: {missing}")
    source = source.select(*SOURCE_COLUMNS).withColumn("event_date", F.to_date("invoice_date"))
    if expected_rows:
        wrong_day = source.filter(F.col("event_date") != F.lit(day.isoformat())).limit(1).count()
        if wrong_day:
            raise ValueError("Input partition contains a record outside its daily window")
    return source


def input_for_invalid_dates(spark: SparkSession, paths: list[Path], expected_rows: int, root: Path = PARTITION_ROOT) -> DataFrame:
    if expected_rows:
        source = spark.read.parquet(*[str(path) for path in paths])
    else:
        metadata_file = next(root.glob("event_date=*/part-*.parquet"))
        source = spark.read.parquet(str(metadata_file)).limit(0)
    missing = sorted(set(SOURCE_COLUMNS) - set(source.columns))
    if missing:
        raise ValueError(f"Unexpected invalid-date schema, missing columns: {missing}")
    source = source.select(*SOURCE_COLUMNS).withColumn("event_date", F.to_date("invoice_date"))
    if expected_rows and source.filter(F.col("invoice_date").isNotNull()).limit(1).count():
        raise ValueError("Invalid-date partition contains a valid timestamp")
    return source


def transform(source: DataFrame, batch_id: str, attempt_id: str, snapshot_id: str) -> tuple[DataFrame, DataFrame]:
    """Apply DOC-02/DOC-04/DOC-05 rules without dropping source rows."""
    w = Window.partitionBy(*BUSINESS_COLUMNS)
    prepared = (
        source.withColumn("duplicate_frequency", F.count(F.lit(1)).over(w))
        .withColumn("is_cancellation", F.upper(F.trim(F.col("invoice_no"))).startswith("C"))
        .withColumn("quantity_in_sql_range", F.col("quantity").between(-2147483648, 2147483647))
    )

    required_identity_bad = (
        F.col("invoice_no").isNull() | (F.length(F.trim(F.col("invoice_no"))) == 0)
        | F.col("stock_code").isNull() | (F.length(F.trim(F.col("stock_code"))) == 0)
    )
    required_numeric_bad = (
        F.col("quantity").isNull() | ~F.col("quantity_in_sql_range")
        | F.col("unit_price").isNull()
    )
    invalid_identity_bad = (
        F.col("row_id").isNull() | ~F.col("row_id").rlike("^[0-9a-f]{64}$")
        | (F.col("snapshot_id") != F.lit(snapshot_id))
        | F.col("source_sheet").isNull()
        | F.col("source_row_number").isNull() | (F.col("source_row_number") <= 0)
    )
    cancel_sign_bad = F.col("is_cancellation") & ~(
        (F.col("quantity") < 0) & (F.col("unit_price") > F.lit(0))
    )
    # Reuse PB04's review signal without inferring validity or product category.
    code_review = F.when(
        F.col("stock_code").rlike(r"[^\p{L}\p{N}]") & (F.length(F.trim("stock_code")) > 0),
        F.lit(DQ11_REVIEW),
    )

    reason = F.concat_ws(
        ",",
        F.when(required_identity_bad, F.lit("DQ01_REQUIRED_IDENTIFIER")),
        F.when(F.col("invoice_date").isNull(), F.lit("DQ02_INVALID_TIMESTAMP")),
        F.when(required_numeric_bad, F.lit("DQ03_INVALID_NUMERIC")),
        F.when(invalid_identity_bad, F.lit("DQ10_INVALID_SOURCE_IDENTITY")),
        F.when(cancel_sign_bad, F.lit("DQ06_DQ07_CANCELLATION_SIGN_CONFLICT")),
    )
    typed = prepared.withColumn("quarantine_reason", reason)
    quarantined = typed.filter(F.length("quarantine_reason") > 0).select(
        *SOURCE_COLUMNS, "event_date",
        F.concat_ws(",", F.col("quarantine_reason"), code_review).alias("dq_reason"),
    )

    status = (
        F.when(F.col("is_cancellation"), F.lit("cancellation"))
        .when((F.col("quantity") < 0) | (F.col("unit_price") < F.lit(0)), F.lit("adjustment"))
        .when((F.col("quantity") == 0) | (F.col("unit_price") == F.lit(0)), F.lit("free_zero"))
        .otherwise(F.lit("sale"))
    )
    dq_reason = F.concat_ws(
        ",",
        code_review,
        F.when((F.col("duplicate_frequency") > 1), F.lit("DQ09_POTENTIAL_DUPLICATE")),
        F.when(
            ~F.col("is_cancellation") & ((F.col("quantity") < 0) | (F.col("unit_price") < F.lit(0))),
            F.lit("DQ07_ADJUSTMENT_REVIEW"),
        ),
        F.when((F.col("quantity") == 0) | (F.col("unit_price") == F.lit(0)), F.lit("DQ08_FREE_ZERO_REVIEW")),
        F.when(F.col("customer_id").isNull(), F.lit("DQ04_MISSING_CUSTOMER_RETAINED")),
    )
    accepted = (
        typed.filter(F.length("quarantine_reason") == 0)
        .withColumn("record_status", status)
        .withColumn("dq_reason", dq_reason)
        .withColumn("sales_amount", (F.col("quantity").cast("decimal(28,4)") * F.col("unit_price")).cast("decimal(28,4)"))
        .withColumn("quantity", F.col("quantity").cast("int"))
        .withColumn("source_row_number", F.col("source_row_number").cast("int"))
        .withColumn("batch_id", F.lit(batch_id))
        .withColumn("attempt_id", F.lit(attempt_id))
        .withColumn("country_name", F.col("country"))
        .select(*WAREHOUSE_COLUMNS, "source_values_json", "event_date", "duplicate_frequency")
    )
    return accepted, quarantined


def file_records(directory: Path) -> list[dict]:
    records = []
    for path in sorted(directory.glob("part-*.parquet")):
        with path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        records.append({
            "path": path.name,
            "size_bytes": path.stat().st_size,
            "sha256": checksum,
        })
    return records


def run(day: date | None, *, output_root: Path = ATTEMPT_ROOT, expected_empty: bool | None = None,
        partition_root: Path = PARTITION_ROOT, snapshot_id: str = SNAPSHOT_ID,
        attempt_id: str | None = None) -> dict:
    manifest = json.loads((partition_root / "partition_manifest.json").read_text())
    with (partition_root / "partition_manifest.json").open("rb") as stream:
        partition_manifest_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if manifest["snapshot_id"] != snapshot_id:
        raise ValueError("Partition manifest snapshot does not match PB04 snapshot")
    snapshot_reconciliation = verify_snapshot_partition_reconciliation(manifest)
    if day is None:
        input_entries, input_paths = verify_invalid_date_files(manifest, partition_root)
        expected = snapshot_reconciliation["invalid_date_row_count"]
        batch_id = invalid_date_batch_identity(snapshot_id)
        start = end = None
        source_partition = "invalid_date"
    else:
        expected = int(manifest["dated_partitions"].get(day.isoformat(), 0))
        input_entries = [entry for entry in manifest["files"] if entry["event_date"] == day.isoformat()]
        input_paths = verify_day_files(day, manifest, expected, partition_root)
        batch_id, start, end = batch_identity(snapshot_id, day)
        source_partition = f"event_date={day.isoformat()}"
    if expected_empty is True and expected != 0:
        raise ValueError(f"Requested empty partition but {source_partition} contains {expected} rows")
    attempt_id = attempt_id or str(uuid4())
    parsed_attempt = UUID(attempt_id)
    if parsed_attempt.version != 4 or str(parsed_attempt) != attempt_id:
        raise ValueError("Expected a canonical UUID4 attempt ID")
    destination = output_root / batch_id / attempt_id
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Attempt output already exists: {destination}")
    destination.mkdir()
    started = perf_counter()
    spark = (
        SparkSession.builder.master("local[2]").appName("RetailInsight-PB06")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.parquet.compression.codec", "snappy")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    try:
        if day is None:
            source = input_for_invalid_dates(spark, input_paths, expected, partition_root).cache()
        else:
            source = input_for_day(spark, day, input_paths, expected, partition_root).cache()
        actual_input = source.count()
        if actual_input != expected:
            raise ValueError(f"Partition count mismatch: manifest={expected}, Spark={actual_input}")
        # DQ10 must be a batch gate, not an arbitrary row-level disposition.
        duplicate_ids = source.groupBy("row_id").count().filter(F.col("count") > 1).limit(1).count()
        if duplicate_ids:
            raise ValueError("Repeated row_id detected in input; DQ10 gate failed")
        accepted, quarantined = transform(source, batch_id, attempt_id, snapshot_id)
        accepted = accepted.cache()
        quarantined = quarantined.cache()
        accepted_count, quarantine_count = accepted.count(), quarantined.count()
        if accepted_count + quarantine_count != actual_input:
            raise ValueError("DQ12 input = accepted + quarantined reconciliation failed")
        if accepted.select("row_id").distinct().count() != accepted_count:
            raise ValueError("Accepted row IDs are not unique")
        if quarantined.select("row_id").distinct().count() != quarantine_count:
            raise ValueError("Quarantined row IDs are not unique")

        accepted.coalesce(1).write.mode("errorifexists").parquet(str(destination / "clean.parquet"))
        quarantined.coalesce(1).write.mode("errorifexists").parquet(str(destination / "quarantine.parquet"))
        counts_by_status = {row["record_status"]: row["count"] for row in accepted.groupBy("record_status").count().collect()}
        reasons = Counter()
        for row in quarantined.select("dq_reason").collect():
            reasons.update(row["dq_reason"].split(","))
        quarantined_candidates = reasons.pop(DQ11_REVIEW, 0)
        accepted_reasons = Counter()
        for row in accepted.select("dq_reason").collect():
            if row["dq_reason"]:
                accepted_reasons.update(row["dq_reason"].split(","))
        duplicate_rows = accepted.filter(F.col("duplicate_frequency") > 1).count()
        signed_amount = accepted.agg(F.sum("sales_amount").alias("amount")).first()["amount"]
        candidate_codes = [
            {"stock_code": row["stock_code"], "row_count": row["count"]}
            for row in accepted.select("stock_code", "dq_reason")
            .unionByName(quarantined.select("stock_code", "dq_reason"))
            .filter(F.array_contains(F.split("dq_reason", ","), DQ11_REVIEW))
            .groupBy("stock_code").count().orderBy("stock_code").collect()
        ]
        dq_report = {
            "rule_version": RULE_VERSION,
            "batch_id": batch_id,
            "attempt_id": attempt_id,
            "input_rows": actual_input,
            "accepted_rows": accepted_count,
            "quarantined_rows": quarantine_count,
            "reconciled": actual_input == accepted_count + quarantine_count,
            "accepted_by_record_status": counts_by_status,
            "quarantine_reason_counts": dict(sorted(reasons.items())),
            "accepted_flag_counts": dict(sorted(accepted_reasons.items())),
            "potential_duplicate_rows_retained": duplicate_rows,
            "signed_sales_amount": str(signed_amount or 0),
            "amount_currency": "GBP",
            "missing_customer_rows_retained": accepted.filter(F.col("customer_id").isNull()).count(),
            "dq11_product_code_review": {
                "candidate_rows": sum(code["row_count"] for code in candidate_codes),
                "candidate_rows_accepted": accepted_reasons.get(DQ11_REVIEW, 0),
                "candidate_rows_quarantined_by_other_rules": quarantined_candidates,
                "candidate_distinct_codes": len(candidate_codes),
                "candidate_code_counts": candidate_codes,
                "screen": "nonblank stock_code contains a character other than a Unicode letter or number",
                "handling": "review flag only; disposition follows other rules; unresolved candidates require exclusion from merchandise metrics",
            },
            "snapshot_partition_reconciliation": snapshot_reconciliation,
        }
        (destination / "dq_report.json").write_text(json.dumps(dq_report, indent=2) + "\n")
        elapsed = round(perf_counter() - started, 3)
        output_manifest = {
            "manifest_version": 1,
            "snapshot_id": snapshot_id,
            "batch_id": batch_id,
            "attempt_id": attempt_id,
            "rule_version": RULE_VERSION,
            "window_start_inclusive": start,
            "window_end_exclusive": end,
            "source_partition": source_partition,
            "source_partition_manifest_sha256": partition_manifest_hash,
            "verified_input_files": [
                {
                    "path": entry["path"],
                    "size_bytes": entry["file_size_bytes"],
                    "sha256": entry["sha256"],
                    "row_count": entry["row_count"],
                }
                for entry in input_entries
            ],
            "input_rows": actual_input,
            "accepted_rows": accepted_count,
            "quarantined_rows": quarantine_count,
            "reconciled": actual_input == accepted_count + quarantine_count,
            "clean_files": file_records(destination / "clean.parquet"),
            "quarantine_files": file_records(destination / "quarantine.parquet"),
            "warehouse_staging_columns": WAREHOUSE_COLUMNS,
            "sales_amount_note": "Calculated decimal(28,4) artifact field; PostgreSQL staging computes it as generated numeric(28,4).",
            "runtime_seconds": elapsed,
        }
        (destination / "output_manifest.json").write_text(json.dumps(output_manifest, indent=2) + "\n")
        return {**output_manifest, "output_path": str(destination)}
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    finally:
        spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partition", help="Historical event date YYYY-MM-DD or invalid_date")
    parser.add_argument("--require-empty", action="store_true")
    args = parser.parse_args()
    selected_day = None if args.partition == "invalid_date" else date.fromisoformat(args.partition)
    print(json.dumps(run(selected_day, expected_empty=True if args.require_empty else None), indent=2))


if __name__ == "__main__":
    main()
