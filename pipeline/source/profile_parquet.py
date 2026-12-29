"""Profile canonical Parquet data and evaluate DOC-02/DOC-09 rules without Excel scans."""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from canonical import CANONICAL_FIELDS, duplicate_signature, is_missing, sha256_file

PROFILE_VERSION = "1.1"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: dict[str, Any]) -> None:
    temp_path = path.with_name(f".{path.name}.tmp")
    temp_path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp_path.replace(path)


def _validate_parquet(conversion_manifest_path: Path) -> tuple[dict[str, Any], list[Path]]:
    conversion_manifest_path = conversion_manifest_path.expanduser().resolve(strict=True)
    conversion = _read_json(conversion_manifest_path)
    root = conversion_manifest_path.parent
    paths: list[Path] = []
    total_rows = 0
    for entry in conversion["files"]:
        path = root / entry["path"]
        if not path.is_file() or path.stat().st_size != entry["file_size_bytes"]:
            raise ValueError(f"Missing or changed Parquet artifact: {path}")
        if sha256_file(str(path)) != entry["sha256"]:
            raise ValueError(f"Parquet checksum mismatch: {path}")
        parquet = pq.ParquetFile(path)
        if parquet.metadata.num_rows != entry["row_count"]:
            raise ValueError(f"Parquet row count mismatch: {path}")
        paths.append(path)
        total_rows += parquet.metadata.num_rows
    if total_rows != conversion["total_source_row_count"]:
        raise ValueError("Parquet total does not match conversion manifest")
    return conversion, paths


def _numeric_distribution(values: list[int] | list[float], frequencies: Counter[Any], decimal: bool) -> dict[str, Any]:
    if not values:
        return {"count": 0, "min": None, "max": None, "mean": None, "stddev": None, "quantiles": {}, "top_values": []}
    array = np.asarray(values, dtype=np.float64)
    percentiles = (0, 1, 5, 25, 50, 75, 95, 99, 100)

    def serial(value: Any) -> int | float | str:
        if decimal:
            return format(Decimal(str(value)).quantize(Decimal("0.0001")), "f")
        return int(value)

    return {
        "count": int(array.size),
        "min": serial(np.min(array)),
        "max": serial(np.max(array)),
        "mean": float(np.mean(array)),
        "stddev_population": float(np.std(array)),
        "quantiles": {f"p{percentile:02d}": serial(np.quantile(array, percentile / 100)) for percentile in percentiles},
        "top_values": [
            {"value": serial(value), "count": count}
            for value, count in frequencies.most_common(20)
        ],
    }


def _quality_rule(rule_id: str, description: str, affected_rows: int, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "description": description,
        "status": "review" if affected_rows else "no_issue_observed",
        "affected_rows": affected_rows,
        "details": details or {},
    }


def profile_parquet(
    conversion_manifest_path: Path,
    profiles_root: Path = Path("data/profiles"),
    force: bool = False,
    batch_size: int = 32768,
) -> tuple[Path, dict[str, Any], dict[str, Any], bool]:
    """Scan Parquet batches once, using SQLite for disk-backed duplicate grouping."""
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    conversion_manifest_path = conversion_manifest_path.expanduser().resolve(strict=True)
    conversion, parquet_paths = _validate_parquet(conversion_manifest_path)
    snapshot_id = conversion["snapshot_id"]
    conversion_sha = sha256_file(str(conversion_manifest_path))
    profiles_root = profiles_root.expanduser().resolve()
    profile_dir = profiles_root / snapshot_id
    profile_path = profile_dir / "profile.json"
    quality_path = profile_dir / "data_quality_report.json"

    if not force and profile_path.is_file() and quality_path.is_file():
        existing = _read_json(profile_path)
        quality = _read_json(quality_path)
        if (
            existing.get("profile_version") == PROFILE_VERSION
            and quality.get("report_version") == PROFILE_VERSION
            and existing.get("conversion_manifest_sha256") == conversion_sha
            and quality.get("conversion_manifest_sha256") == conversion_sha
        ):
            return profile_dir, existing, quality, False
        raise FileExistsError("Existing profile refers to a different conversion; use --force to refresh")

    profile_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    schema = pq.ParquetFile(parquet_paths[0]).schema_arrow
    total_rows = 0
    missing_counts = Counter()
    canonical_null_counts = Counter()
    distinct = {field: set() for field in ("invoice_no", "stock_code", "customer_id", "country")}
    invoices_with_c_prefix: set[str] = set()
    cancellation_lines = 0
    cancellation_quantity_sign_inconsistent = 0
    cancellation_nonpositive_price = 0
    cancellation_inconsistent_rows = 0
    negative_quantity_non_cancellation = 0
    negative_price_rows = 0
    negative_or_adjustment_rows = 0
    zero_quantity_rows = 0
    zero_price_rows = 0
    zero_measure_rows = 0
    invalid_numeric = Counter()
    invalid_timestamp = 0
    missing_or_invalid_date_rows = 0
    missing_or_invalid_numeric_rows = 0
    missing_identity_rows = 0
    missing_optional_text_rows = 0
    quantity_values: list[int] = []
    price_values: list[float] = []
    quantity_frequencies: Counter[int] = Counter()
    price_frequencies: Counter[Decimal] = Counter()
    timestamp_min: datetime | None = None
    timestamp_max: datetime | None = None
    unusual_code_rows = 0
    unusual_codes: set[str] = set()

    with tempfile.TemporaryDirectory(prefix="retailinsight-profile-") as scratch:
        connection = sqlite3.connect(Path(scratch) / "duplicate_groups.sqlite3")
        connection.execute("PRAGMA journal_mode=OFF")
        connection.execute("PRAGMA synchronous=OFF")
        connection.execute("CREATE TABLE business_groups (signature TEXT PRIMARY KEY, row_count INTEGER NOT NULL)")
        connection.execute("CREATE TABLE row_ids (row_id TEXT PRIMARY KEY)")
        duplicate_row_id_count = 0
        try:
            for parquet_path in parquet_paths:
                parquet = pq.ParquetFile(parquet_path)
                for batch in parquet.iter_batches(batch_size=batch_size):
                    records = batch.to_pylist()
                    group_inserts: list[tuple[str]] = []
                    id_inserts: list[tuple[str]] = []
                    for record in records:
                        total_rows += 1
                        raw_values = json.loads(record["source_values_json"])
                        source_header_by_field = {
                            "invoice_no": "Invoice",
                            "stock_code": "StockCode",
                            "description": "Description",
                            "quantity": "Quantity",
                            "invoice_date": "InvoiceDate",
                            "unit_price": "Price",
                            "customer_id": "Customer ID",
                            "country": "Country",
                        }
                        for field in schema.names:
                            value = (
                                raw_values.get(source_header_by_field[field])
                                if field in source_header_by_field
                                else record[field]
                            )
                            if is_missing(value):
                                missing_counts[field] += 1
                            if field in CANONICAL_FIELDS and record[field] is None:
                                canonical_null_counts[field] += 1
                        for field in distinct:
                            value = record[field]
                            if not is_missing(value):
                                distinct[field].add(value)

                        invoice = record["invoice_no"]
                        is_cancellation = bool(invoice and invoice[:1].upper() == "C")
                        quantity = record["quantity"]
                        price = record["unit_price"]
                        identity_missing = is_missing(invoice) or is_missing(record["stock_code"])
                        missing_identity_rows += int(identity_missing)
                        missing_optional_text_rows += int(
                            is_missing(record["description"]) or is_missing(record["country"])
                        )
                        if is_cancellation:
                            cancellation_lines += 1
                            invoices_with_c_prefix.add(invoice)
                            if quantity is not None and quantity >= 0:
                                cancellation_quantity_sign_inconsistent += 1
                            if price is not None and price <= 0:
                                cancellation_nonpositive_price += 1
                            if (quantity is not None and quantity >= 0) or (price is not None and price <= 0):
                                cancellation_inconsistent_rows += 1
                        if quantity is not None:
                            quantity_values.append(quantity)
                            quantity_frequencies[quantity] += 1
                            if quantity == 0:
                                zero_quantity_rows += 1
                            if quantity < 0 and not is_cancellation:
                                negative_quantity_non_cancellation += 1
                        elif not is_missing(raw_values.get("Quantity")):
                            invalid_numeric["quantity"] += 1
                        if price is not None:
                            price_values.append(float(price))
                            price_frequencies[price] += 1
                            if price == 0:
                                zero_price_rows += 1
                            if price < 0:
                                negative_price_rows += 1
                        elif not is_missing(raw_values.get("Price")):
                            invalid_numeric["unit_price"] += 1
                        quantity_invalid = quantity is None and not is_missing(raw_values.get("Quantity"))
                        price_invalid = price is None and not is_missing(raw_values.get("Price"))
                        quantity_missing = is_missing(raw_values.get("Quantity"))
                        price_missing = is_missing(raw_values.get("Price"))
                        missing_or_invalid_numeric_rows += int(
                            quantity_invalid or price_invalid or quantity_missing or price_missing
                        )
                        invoice_date = record["invoice_date"]
                        if invoice_date is not None:
                            if timestamp_min is None or invoice_date < timestamp_min:
                                timestamp_min = invoice_date
                            if timestamp_max is None or invoice_date > timestamp_max:
                                timestamp_max = invoice_date
                        elif not is_missing(raw_values.get("InvoiceDate")):
                            invalid_timestamp += 1
                        if is_missing(raw_values.get("InvoiceDate")) or (
                            record["invoice_date"] is None and not is_missing(raw_values.get("InvoiceDate"))
                        ):
                            missing_or_invalid_date_rows += 1

                        stock_code = record["stock_code"]
                        if stock_code and any(not char.isalnum() for char in stock_code):
                            unusual_code_rows += 1
                            unusual_codes.add(stock_code)
                        negative_or_adjustment_rows += int(
                            (quantity is not None and quantity < 0 and not is_cancellation)
                            or (price is not None and price < 0)
                        )
                        zero_measure_rows += int(quantity == 0 or price == 0)
                        group_inserts.append((duplicate_signature(raw_values),))
                        id_inserts.append((record["row_id"],))

                    connection.executemany(
                        "INSERT INTO business_groups(signature, row_count) VALUES (?, 1) "
                        "ON CONFLICT(signature) DO UPDATE SET row_count = row_count + 1",
                        group_inserts,
                    )
                    for row_id, in id_inserts:
                        cursor = connection.execute("INSERT OR IGNORE INTO row_ids(row_id) VALUES (?)", (row_id,))
                        if cursor.rowcount == 0:
                            duplicate_row_id_count += 1
                    connection.commit()

            duplicate_groups, duplicate_rows_in_groups, excess_candidates = connection.execute(
                "SELECT COUNT(*), COALESCE(SUM(row_count), 0), COALESCE(SUM(row_count - 1), 0) "
                "FROM business_groups WHERE row_count > 1"
            ).fetchone()
        finally:
            connection.close()

    source_field_names = list(CANONICAL_FIELDS)
    source_missing = {field: missing_counts[field] for field in source_field_names}
    missing_summary = {
        field: {
            "missing_count": missing_counts[field],
            "missing_percent": round((missing_counts[field] / total_rows * 100) if total_rows else 0.0, 6),
        }
        for field in schema.names
    }
    quality_rules = [
        _quality_rule("DQ01", "Invoice or stock code missing", missing_identity_rows, {"missing_invoice_no_rows": source_missing["invoice_no"], "missing_stock_code_rows": source_missing["stock_code"]}),
        _quality_rule("DQ02", "Invoice date missing or invalid", missing_or_invalid_date_rows, {"missing_rows": source_missing["invoice_date"], "invalid_nonmissing_rows": invalid_timestamp}),
        _quality_rule("DQ03", "Quantity or unit price missing or invalid", missing_or_invalid_numeric_rows, {"missing_quantity_rows": missing_counts["quantity"], "invalid_quantity_rows": invalid_numeric["quantity"], "missing_unit_price_rows": missing_counts["unit_price"], "invalid_unit_price_rows": invalid_numeric["unit_price"]}),
        _quality_rule("DQ04", "Customer ID missing; preserve and map to unknown in the warehouse", source_missing["customer_id"]),
        _quality_rule("DQ05", "Description or country missing; preserve and handle explicitly downstream", missing_optional_text_rows, {"missing_description_rows": source_missing["description"], "missing_country_rows": source_missing["country"]}),
        _quality_rule("DQ06", "Cancellation invoice prefix and signed fields", cancellation_inconsistent_rows, {"cancellation_line_rows": cancellation_lines, "distinct_cancellation_invoices": len(invoices_with_c_prefix), "cancellation_nonnegative_quantity_rows": cancellation_quantity_sign_inconsistent, "cancellation_nonpositive_price_rows": cancellation_nonpositive_price}),
        _quality_rule("DQ07", "Negative quantities without cancellation prefix or negative unit prices", negative_or_adjustment_rows, {"negative_quantity_non_cancellation_rows": negative_quantity_non_cancellation, "negative_price_rows": negative_price_rows}),
        _quality_rule("DQ08", "Zero quantity or unit price requires review and must not be treated as positive revenue", zero_measure_rows, {"zero_quantity_rows": zero_quantity_rows, "zero_unit_price_rows": zero_price_rows}),
        _quality_rule("DQ09", "Potential exact business-field duplicates; retain pending review", int(duplicate_rows_in_groups), {"duplicate_groups": int(duplicate_groups), "rows_in_groups": int(duplicate_rows_in_groups), "excess_duplicate_candidates": int(excess_candidates)}),
        _quality_rule("DQ10", "Repeated stable row IDs", duplicate_row_id_count, {"duplicate_row_id_count": duplicate_row_id_count}),
        _quality_rule("DQ11", "Stock codes containing spaces or non-alphanumeric symbols are review candidates only", unusual_code_rows, {"distinct_candidate_codes": len(unusual_codes), "candidate_code_examples": sorted(unusual_codes)[:30]}),
    ]
    reconciliation_ok = total_rows == conversion["total_source_row_count"] and duplicate_row_id_count == 0
    quality_rules.append(
        {
            "rule_id": "DQ12",
            "description": "Source-to-Parquet row reconciliation and stable row ID uniqueness",
            "status": "pass" if reconciliation_ok else "fail",
            "affected_rows": 0 if reconciliation_ok else abs(total_rows - conversion["total_source_row_count"]) + duplicate_row_id_count,
            "details": {
                "source_total_rows": conversion["total_source_row_count"],
                "parquet_total_rows": total_rows,
                "distinct_row_ids": total_rows - duplicate_row_id_count,
            },
        }
    )

    profile: dict[str, Any] = {
        "profile_version": PROFILE_VERSION,
        "snapshot_id": snapshot_id,
        "source_sha256": conversion["source_sha256"],
        "conversion_manifest_sha256": conversion_sha,
        "profiled_at_utc": datetime.now(timezone.utc).isoformat(),
        "processing_runtime_seconds": round(time.perf_counter() - started, 3),
        "total_records": total_rows,
        "column_count": len(schema.names),
        "columns": [
            {"name": field.name, "arrow_type": str(field.type), "nullable_in_schema": field.nullable}
            for field in schema
        ],
        "missing_values": missing_summary,
        "source_field_missing_values": source_missing,
        "canonical_null_counts_including_invalid_parse": dict(canonical_null_counts),
        "distinct_counts": {
            "invoices": len(distinct["invoice_no"]),
            "products": len(distinct["stock_code"]),
            "known_customers": len(distinct["customer_id"]),
            "countries": len(distinct["country"]),
            "cancellation_invoices": len(invoices_with_c_prefix),
        },
        "invoice_timestamp": {
            "min": timestamp_min.isoformat(sep=" ") if timestamp_min else None,
            "max": timestamp_max.isoformat(sep=" ") if timestamp_max else None,
            "missing_count": source_missing["invoice_date"],
            "invalid_nonmissing_count": invalid_timestamp,
        },
        "quantity": {
            "distribution": _numeric_distribution(quantity_values, quantity_frequencies, decimal=False),
            "zero_count": zero_quantity_rows,
            "negative_count": sum(1 for value in quantity_values if value < 0),
            "negative_without_cancellation_count": negative_quantity_non_cancellation,
            "invalid_nonmissing_count": invalid_numeric["quantity"],
        },
        "unit_price": {
            "distribution": _numeric_distribution(price_values, price_frequencies, decimal=True),
            "zero_count": zero_price_rows,
            "negative_count": negative_price_rows,
            "invalid_nonmissing_count": invalid_numeric["unit_price"],
        },
        "cancellations": {
            "line_count": cancellation_lines,
            "distinct_invoice_count": len(invoices_with_c_prefix),
            "quantity_sign_inconsistent_rows": cancellation_quantity_sign_inconsistent,
            "nonpositive_price_rows": cancellation_nonpositive_price,
        },
        "potential_duplicates": {
            "groups": int(duplicate_groups),
            "rows_in_groups": int(duplicate_rows_in_groups),
            "excess_duplicate_candidates": int(excess_candidates),
        },
        "unusual_product_code_candidates": {
            "rows": unusual_code_rows,
            "distinct_codes": len(unusual_codes),
            "examples": sorted(unusual_codes)[:30],
            "candidate_rule": "contains whitespace or a non-alphanumeric character; this is a review flag, not a classification",
        },
        "numeric_invalid_value_counts": {
            "quantity": invalid_numeric["quantity"],
            "unit_price": invalid_numeric["unit_price"],
        },
    }
    quality_report = {
        "report_version": PROFILE_VERSION,
        "snapshot_id": snapshot_id,
        "source_sha256": conversion["source_sha256"],
        "conversion_manifest_sha256": conversion_sha,
        "total_records": total_rows,
        "rules": quality_rules,
        "overall_reconciliation_status": "pass" if reconciliation_ok else "fail",
        "disposition": "Analysis only: no source rows were deleted, cleaned, quarantined, or loaded into the warehouse.",
    }
    profile_dir.mkdir(parents=True, exist_ok=True)
    _write_json(profile_path, profile)
    _write_json(quality_path, quality_report)
    return profile_dir, profile, quality_report, True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conversion-manifest", type=Path, required=True)
    parser.add_argument("--profiles-root", type=Path, default=Path("data/profiles"))
    parser.add_argument("--batch-size", type=int, default=32768)
    parser.add_argument("--force", action="store_true", help="Recompute profile from verified Parquet")
    args = parser.parse_args()
    output_dir, profile, quality, created = profile_parquet(
        args.conversion_manifest,
        profiles_root=args.profiles_root,
        force=args.force,
        batch_size=args.batch_size,
    )
    print(json.dumps({"created": created, "profile_dir": str(output_dir), "profile": profile, "data_quality_report": quality}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
