"""Validate one PB06 attempt against immutable snapshot and partition evidence."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.replay.simulate import batch_window
from pipeline.source.canonical import make_row_id

RULE_VERSION = "pb06-v1.2.0"
DQ11 = "DQ11_PRODUCT_CODE_REVIEW"
STAGE = (
    "attempt_id", "batch_id", "snapshot_id", "row_id", "source_sheet",
    "source_row_number", "invoice_no", "stock_code", "description", "customer_id",
    "country_name", "invoice_date", "quantity", "unit_price", "is_cancellation",
    "record_status", "dq_reason",
)
ARTIFACT_COLUMNS = (*STAGE[:14], "sales_amount", *STAGE[14:])
LINEAGE = ("snapshot_id", "row_id", "source_sheet", "source_row_number", "source_values_json")
CLEAN_TYPES = {
    **dict.fromkeys(STAGE, pa.string()), "source_row_number": pa.int32(),
    "quantity": pa.int32(), "invoice_date": pa.timestamp("us"),
    "unit_price": pa.decimal128(18, 4), "sales_amount": pa.decimal128(28, 4),
    "is_cancellation": pa.bool_(), "source_values_json": pa.string(), "event_date": pa.date32(),
    "duplicate_frequency": pa.int64(),
}
QUARANTINE_TYPES = {
    k: CLEAN_TYPES[k] for k in (*LINEAGE, "invoice_no", "stock_code", "description",
                                "customer_id", "invoice_date", "unit_price", "event_date", "dq_reason")
} | {"quantity": pa.int64(), "source_row_number": pa.int64(), "country": pa.string()}


@dataclass(frozen=True)
class Attempt:
    manifest: dict
    snapshot: dict
    path: Path
    checksum: str
    first: date
    end: date
    rows: list[dict]
    amount: Decimal
    dq11_rows: int
    unknown_review_rows: int


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def json_file(path):
    def unique_pairs(pairs):
        fields = {}
        for key, value in pairs:
            require(key not in fields, f"Duplicate JSON field: {key}")
            fields[key] = value
        return fields

    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=unique_pairs), digest(raw)


def read_checked(path, entry, size_key):
    raw = path.read_bytes()
    require(len(raw) == entry[size_key] and digest(raw) == entry["sha256"],
            f"Invalid artifact size or checksum: {path}")
    return pq.ParquetFile(pa.BufferReader(raw))


def read_outputs(root, entries, types):
    require(entries and isinstance(entries, list), f"Missing Parquet outputs: {root}")
    names = [item["path"] for item in entries]
    require(all(re.fullmatch(r"part-[\w.-]+\.parquet", name) for name in names)
            and len(names) == len(set(names)) and set(names) == {p.name for p in root.glob("*.parquet")},
            f"Invalid or incomplete artifact inventory: {root}")
    rows = []
    for entry in entries:
        file = read_checked(root / entry["path"], entry, "size_bytes")
        require({f.name: f.type for f in file.schema_arrow} == types,
                f"Unexpected Parquet schema: {root / entry['path']}")
        rows.extend(file.read().to_pylist())
    return rows


def validate(path, expected_sha256, source_path, partition_path):
    manifest, checksum = json_file(path)
    require(checksum == expected_sha256, "Output manifest SHA-256 mismatch")
    snapshot, _ = json_file(source_path)
    partitions, partition_hash = json_file(partition_path)
    snapshot_id = manifest["snapshot_id"]
    require(re.fullmatch("[0-9a-f]{64}", snapshot_id)
            and snapshot_id == snapshot["snapshot_id"] == snapshot["sha256"] == partitions["snapshot_id"],
            "Snapshot identity mismatch")
    require(snapshot["file_size_bytes"] > 0 and datetime.fromisoformat(snapshot["acquisition_timestamp_utc"]).tzinfo,
            "Invalid registered source metadata")
    require(manifest["manifest_version"] == 1 and manifest["rule_version"] == RULE_VERSION
            and manifest["warehouse_staging_columns"] == list(ARTIFACT_COLUMNS),
            "Unsupported manifest schema or rule version")
    attempt_id = UUID(manifest["attempt_id"])
    require(attempt_id.version == 4 and str(attempt_id) == manifest["attempt_id"]
            and path.parent.name == str(attempt_id) and path.parent.parent.name == manifest["batch_id"],
            "Attempt path or identifier mismatch")
    day = date.fromisoformat(manifest["window_start_inclusive"][:10])
    window = batch_window(snapshot_id, day)
    require(window["batch_id"] == manifest["batch_id"]
            and window["window_start"] == manifest["window_start_inclusive"]
            and window["window_end"] == manifest["window_end_exclusive"],
            "Invalid deterministic daily batch identity")
    folder = f"event_date={day}"
    require(manifest["source_partition"] == folder
            and manifest["source_partition_manifest_sha256"] == partition_hash,
            "Source partition provenance mismatch")
    counts = partitions["dated_partitions"]
    first, end = date.fromisoformat(min(counts)), date.fromisoformat(max(counts)) + timedelta(days=1)
    require(first <= day < end, "Date outside the registered historical range")
    total = sum(counts.values()) + partitions["invalid_date_row_count"]
    require(total == partitions["source_row_count"] == snapshot["total_source_row_count"],
            "Snapshot row totals differ")

    expected = counts.get(str(day), 0)
    entries = [item for item in partitions["files"] if item["event_date"] == str(day)]
    expected_files = [dict(path=e["path"], size_bytes=e["file_size_bytes"], sha256=e["sha256"],
                           row_count=e["row_count"]) for e in entries]
    require(manifest["verified_input_files"] == expected_files, "Input file inventory differs from PB05")
    source_rows = {}
    for entry in expected_files:
        name = Path(entry["path"])
        require(name.parent.as_posix() == folder and name.suffix == ".parquet", "Unexpected input path")
        file = read_checked(partition_path.parent / name, entry, "size_bytes")
        require(file.metadata.num_rows == entry["row_count"], "Source file row count mismatch")
        for row in file.read(columns=list(LINEAGE)).to_pylist():
            key = row["row_id"]
            require(key not in source_rows and row["snapshot_id"] == snapshot_id
                    and key == make_row_id(snapshot_id, row["source_sheet"], row["source_row_number"]),
                    "Duplicate or invalid source identity")
            source_rows[key] = row
    require(len(source_rows) == expected, "Source partition row count mismatch")

    clean = read_outputs(path.parent / "clean.parquet", manifest["clean_files"], CLEAN_TYPES)
    quarantine = read_outputs(path.parent / "quarantine.parquet", manifest["quarantine_files"], QUARANTINE_TYPES)
    entries = manifest["input_rows"], manifest["accepted_rows"], manifest["quarantined_rows"]
    require(all(type(n) is int and n >= 0 for n in entries)
            and entries == (expected, len(clean), len(quarantine))
            and expected == len(clean) + len(quarantine) and manifest["reconciled"] is True,
            "Manifest row counts do not reconcile")
    for row in (*clean, *quarantine):
        require(source_rows.pop(row["row_id"], None) == {k: row[k] for k in LINEAGE},
                "Artifact source identity or lineage differs from input")
        require(row["event_date"] == day and row["invoice_date"] is not None
                and row["invoice_date"].date() == day, "Artifact row outside daily window")
    require(not source_rows, "Missing source IDs")
    quarantine_reasons = Counter()
    for row in quarantine:
        require(isinstance(row["dq_reason"], str) and row["dq_reason"], "Quarantine reason missing")
        quarantine_reasons.update(row["dq_reason"].split(","))
    amount = Decimal("0.0000")
    dq11_rows = unknown_review_rows = 0
    statuses = dict.fromkeys(("sale", "cancellation", "adjustment", "free_zero"), 0)
    for row in clean:
        require(row["attempt_id"] == str(attempt_id) and row["batch_id"] == manifest["batch_id"],
                "Clean row attempt or batch mismatch")
        require(row["invoice_no"] and row["invoice_no"].strip() and row["stock_code"]
                and row["stock_code"].strip() and row["quantity"] is not None
                and row["unit_price"] is not None and row["record_status"] in statuses,
                "Invalid required staging field")
        cancel = row["invoice_no"][:1].upper() == "C"
        quantity, price = row["quantity"], row["unit_price"]
        status = ("cancellation" if cancel and quantity < 0 and price > 0 else
                  None if cancel else "adjustment" if quantity < 0 or price < 0 else
                  "free_zero" if quantity == 0 or price == 0 else "sale")
        require(row["is_cancellation"] is cancel and row["record_status"] == status
                and row["sales_amount"] == quantity * price, "Invalid status or decimal amount")
        statuses[status] += 1
        amount += row["sales_amount"]
        dq11_rows += DQ11 in (row["dq_reason"] or "").split(",")
        unknown_review_rows += row["dq_reason"] is None
    report, _ = json_file(path.parent / "dq_report.json")
    quarantined_candidates = quarantine_reasons.pop(DQ11, 0)
    require(all(report[key] == manifest[key] for key in (
        "batch_id", "attempt_id", "rule_version", "input_rows", "accepted_rows", "quarantined_rows", "reconciled"
    )) and Decimal(report["signed_sales_amount"]) == amount and report["amount_currency"] == "GBP"
            and report["accepted_by_record_status"] == {k: n for k, n in statuses.items() if n}
            and report["quarantine_reason_counts"] == dict(quarantine_reasons)
            and report["dq11_product_code_review"]["candidate_rows_accepted"] == dq11_rows
            and report["dq11_product_code_review"]["candidate_rows_quarantined_by_other_rules"]
                == quarantined_candidates
            and report["dq11_product_code_review"]["candidate_rows"] == dq11_rows + quarantined_candidates,
            "DQ report disagrees with validated artifact")
    return Attempt(manifest, snapshot, path, checksum, first, end, clean, amount,
                   dq11_rows, unknown_review_rows)
