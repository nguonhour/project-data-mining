"""Build and verify an event-date partition set from the PB04 conversion manifest."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile
from time import perf_counter

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

INVALID = "invalid_date"
VERSION = 1


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified_part(root, entry):
    path = root / entry["path"]
    if path.stat().st_size != entry["file_size_bytes"] or digest(path) != entry["sha256"]:
        raise ValueError(f"Parquet bytes differ from manifest: {path}")
    part = pq.ParquetFile(path)
    if part.metadata.num_rows != entry["row_count"]:
        raise ValueError(f"Parquet row count differs from manifest: {path}")
    return part


def partition(conversion_path):
    started = perf_counter()
    source = json.loads(conversion_path.read_text())
    snapshot = source["snapshot_id"]
    if not re.fullmatch(r"[0-9a-f]{64}", snapshot):
        raise ValueError("Invalid snapshot ID")
    manifest_hash = digest(conversion_path)
    root = conversion_path.parent
    destination = root / "event_partitions"
    parts = [verified_part(root, item) for item in source["files"]]
    expected = source["total_source_row_count"]
    if not parts or sum(p.metadata.num_rows for p in parts) != expected:
        raise ValueError("Conversion manifest does not reconcile")
    schema = parts[0].schema_arrow
    if any(part.schema_arrow != schema for part in parts):
        raise ValueError("Canonical schemas differ")
    if schema.field("invoice_date").type != pa.timestamp("ms"):
        raise ValueError("Expected timezone-naive canonical timestamp[ms]")

    if destination.exists():
        cached = json.loads((destination / "partition_manifest.json").read_text())
        if (cached["version"], cached["snapshot_id"], cached["conversion_manifest_sha256"]) != (
            VERSION, snapshot, manifest_hash
        ):
            raise ValueError("Existing partitions belong to a different conversion")
        verify_set(destination, cached, expected)
        return cached, False

    counts = Counter()

    def batches():
        for part in parts:
            for batch in part.iter_batches(batch_size=8192):
                dates = pc.fill_null(pc.strftime(batch.column("invoice_date"), format="%Y-%m-%d"), INVALID)
                for item in pc.value_counts(dates).to_pylist():
                    counts[item["values"]] += item["counts"]
                yield batch.append_column("event_date", dates)

    stage_schema = schema.append(pa.field("event_date", pa.string()))
    fmt = ds.ParquetFileFormat()
    with tempfile.TemporaryDirectory(prefix=".event-partitions-", dir=root) as temp:
        pending = Path(temp) / "ready"
        ds.write_dataset(
            batches(), pending, schema=stage_schema, format=fmt,
            file_options=fmt.make_write_options(compression="zstd"),
            partitioning=ds.partitioning(pa.schema([("event_date", pa.string())]), flavor="hive"),
            max_open_files=32, max_rows_per_group=8192, min_rows_per_group=4096,
        )
        pending.mkdir(exist_ok=True)
        invalid = pending / f"event_date={INVALID}"
        if invalid.exists():
            invalid.rename(pending / INVALID)
        files = []
        for path in sorted(pending.glob("*/*.parquet")):
            name = path.parent.name.removeprefix("event_date=")
            metadata = pq.ParquetFile(path).metadata
            files.append({
                "path": path.relative_to(pending).as_posix(),
                "event_date": None if name == INVALID else name,
                "row_count": metadata.num_rows,
                "file_size_bytes": path.stat().st_size,
                "sha256": digest(path),
            })
        invalid_count = counts.pop(INVALID, 0)
        manifest = {
            "version": VERSION,
            "snapshot_id": snapshot,
            "conversion_manifest_sha256": manifest_hash,
            "source_row_count": expected,
            "dated_partitions": dict(sorted(counts.items())),
            "invalid_date_row_count": invalid_count,
            "invalid_date_reason": "Canonical invoice_date is null; original cell retained in source_values_json.",
            "files": files,
        }
        verify_set(pending, manifest, expected, verify_bytes=False)
        manifest["elapsed_seconds"] = round(perf_counter() - started, 3)
        (pending / "partition_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        pending.rename(destination)
    return manifest, True


def verify_set(root, manifest, expected, *, verify_bytes=True):
    counts = Counter()
    registered = set()
    for entry in manifest["files"]:
        if entry["path"] in registered:
            raise ValueError("Duplicate file in partition manifest")
        registered.add(entry["path"])
        if verify_bytes:
            verified_part(root, entry)
        counts[entry["event_date"]] += entry["row_count"]
    actual = {p.relative_to(root).as_posix() for p in root.glob("*/*.parquet")}
    invalid_count = counts.pop(None, 0)
    if (actual != registered or counts != manifest["dated_partitions"]
            or invalid_count != manifest["invalid_date_row_count"]
            or sum(counts.values()) + invalid_count != expected
            or manifest["source_row_count"] != expected):
        raise ValueError("Event partitions do not reconcile with the conversion manifest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("conversion_manifest", type=Path)
    args = parser.parse_args()
    manifest, created = partition(args.conversion_manifest)
    print(json.dumps({
        "created": created,
        "source_rows": manifest["source_row_count"],
        "dated_partitions": len(manifest["dated_partitions"]),
        "invalid_date_rows": manifest["invalid_date_row_count"],
        "files": len(manifest["files"]),
        "build_seconds": manifest["elapsed_seconds"],
    }, indent=2))


if __name__ == "__main__":
    main()
