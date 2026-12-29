"""Convert a verified UCI workbook once into immutable, canonical Parquet artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from openpyxl import load_workbook

from canonical import (
    PARQUET_SCHEMA,
    canonical_text,
    make_row_id,
    parse_invoice_date,
    parse_quantity,
    parse_unit_price,
    sha256_file,
    source_json_value,
)

CONVERSION_VERSION = "1.0"
DEFAULT_MAPPING = Path("config/source_column_mapping.json")


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _mapping_sha256(mapping_path: Path) -> str:
    return hashlib.sha256(mapping_path.read_bytes()).hexdigest()


def _source_paths(workbook: Path, manifest_path: Path | None) -> tuple[Path, dict[str, Any]]:
    workbook = workbook.expanduser().resolve(strict=True)
    manifest_path = manifest_path or workbook.parent / "source_manifest.json"
    manifest_path = manifest_path.expanduser().resolve(strict=True)
    manifest = _read_json(manifest_path)
    actual_sha = sha256_file(str(workbook))
    if actual_sha != manifest.get("sha256") or actual_sha != manifest.get("snapshot_id"):
        raise ValueError("Workbook checksum does not match source manifest snapshot_id")
    if workbook.stat().st_size != manifest.get("file_size_bytes"):
        raise ValueError("Workbook size does not match source manifest")
    return workbook, manifest


def _validate_cached_snapshot(
    snapshot_dir: Path, source_manifest: dict[str, Any], mapping_sha: str
) -> dict[str, Any] | None:
    conversion_manifest_path = snapshot_dir / "conversion_manifest.json"
    if not snapshot_dir.exists():
        return None
    if not conversion_manifest_path.is_file():
        raise FileExistsError(
            f"Staged snapshot directory exists without a conversion manifest: {snapshot_dir}"
        )
    manifest = _read_json(conversion_manifest_path)
    if (
        manifest.get("snapshot_id") != source_manifest["snapshot_id"]
        or manifest.get("source_sha256") != source_manifest["sha256"]
        or manifest.get("mapping_sha256") != mapping_sha
        or manifest.get("conversion_version") != CONVERSION_VERSION
    ):
        raise FileExistsError("Existing Parquet snapshot was made from different source or mapping")

    total_rows = 0
    expected_sheet_counts = {
        item["name"]: item["row_count"] for item in source_manifest.get("worksheets", [])
    }
    observed_sheet_counts: dict[str, int] = {}
    for part in manifest.get("files", []):
        part_path = snapshot_dir / part["path"]
        if not part_path.is_file():
            raise FileExistsError(f"Recorded Parquet part is missing: {part_path}")
        if part_path.stat().st_size != part["file_size_bytes"]:
            raise FileExistsError(f"Recorded Parquet part size changed: {part_path}")
        if sha256_file(str(part_path)) != part["sha256"]:
            raise FileExistsError(f"Recorded Parquet part checksum changed: {part_path}")
        metadata = pq.ParquetFile(part_path).metadata
        if metadata.num_rows != part["row_count"]:
            raise FileExistsError(f"Recorded Parquet part row count changed: {part_path}")
        sheet_name = part.get("source_sheet")
        if sheet_name not in expected_sheet_counts or metadata.num_rows != expected_sheet_counts[sheet_name]:
            raise FileExistsError(f"Parquet part count does not match source sheet: {part_path}")
        if sheet_name in observed_sheet_counts:
            raise FileExistsError(f"Duplicate Parquet part for source sheet: {sheet_name}")
        observed_sheet_counts[sheet_name] = metadata.num_rows
        total_rows += metadata.num_rows
    if observed_sheet_counts != expected_sheet_counts:
        raise FileExistsError("Cached Parquet sheet set does not match source manifest")
    if total_rows != source_manifest["total_source_row_count"]:
        raise FileExistsError("Cached Parquet row count does not match source manifest")
    return manifest


def _is_empty_row(values: tuple[Any, ...]) -> bool:
    return all(value is None or (isinstance(value, str) and not value.strip()) for value in values)


def _record_from_source(
    values: tuple[Any, ...],
    headers: list[str],
    field_map: dict[str, str],
    snapshot_id: str,
    source_sheet: str,
    source_row_number: int,
) -> dict[str, Any]:
    source_values = {header: source_json_value(value) for header, value in zip(headers, values)}
    by_canonical = {
        canonical_name: values[headers.index(source_header)]
        for source_header, canonical_name in field_map.items()
    }
    return {
        "row_id": make_row_id(snapshot_id, source_sheet, source_row_number),
        "snapshot_id": snapshot_id,
        "source_sheet": source_sheet,
        "source_row_number": source_row_number,
        "invoice_no": canonical_text(by_canonical["invoice_no"]),
        "stock_code": canonical_text(by_canonical["stock_code"]),
        "description": canonical_text(by_canonical["description"]),
        "quantity": parse_quantity(by_canonical["quantity"]),
        "invoice_date": parse_invoice_date(by_canonical["invoice_date"]),
        "unit_price": parse_unit_price(by_canonical["unit_price"]),
        "customer_id": canonical_text(by_canonical["customer_id"]),
        "country": canonical_text(by_canonical["country"]),
        "source_values_json": json.dumps(
            source_values, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ),
    }


def convert_workbook(
    workbook_path: Path,
    output_root: Path = Path("data/staged"),
    source_manifest_path: Path | None = None,
    mapping_path: Path = DEFAULT_MAPPING,
    batch_size: int = 8192,
) -> tuple[Path, dict[str, Any], bool]:
    """Stream source worksheet rows to Parquet and atomically publish a snapshot."""
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    workbook_path, source_manifest = _source_paths(workbook_path, source_manifest_path)
    mapping_path = mapping_path.expanduser().resolve(strict=True)
    mapping = _read_json(mapping_path)
    fields = mapping["fields"]
    verified_headers = mapping["verified_headers_in_order"]
    if mapping.get("verified_snapshot_id") != source_manifest["snapshot_id"]:
        raise ValueError("Column mapping is not approved for this snapshot")
    field_map = {field["source_header"]: field["canonical_name"] for field in fields}
    if list(field_map) != verified_headers:
        raise ValueError("Mapping field order differs from verified source headers")

    output_root = output_root.expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    snapshot_dir = output_root / source_manifest["snapshot_id"]
    mapping_sha = _mapping_sha256(mapping_path)
    cached = _validate_cached_snapshot(snapshot_dir, source_manifest, mapping_sha)
    if cached is not None:
        return snapshot_dir, cached, False

    source_sheet_info = {item["name"]: item for item in source_manifest["worksheets"]}
    expected_sheet_names = source_manifest["worksheet_names"]
    with tempfile.TemporaryDirectory(prefix=f".{source_manifest['snapshot_id']}.tmp-", dir=output_root) as temp_name:
        staging_dir = Path(temp_name)
        workbook = load_workbook(workbook_path, read_only=True, data_only=False)
        file_entries: list[dict[str, Any]] = []
        try:
            actual_sheet_names = workbook.sheetnames
            if actual_sheet_names != expected_sheet_names:
                raise ValueError("Workbook worksheet names differ from verified source manifest")
            for sheet_index, worksheet in enumerate(workbook.worksheets, start=1):
                part_name = f"part-{sheet_index:02d}.parquet"
                part_path = staging_dir / part_name
                header_values: list[Any] | None = None
                headers: list[str] = []
                batch: list[dict[str, Any]] = []
                row_count = 0
                writer = pq.ParquetWriter(
                    part_path,
                    PARQUET_SCHEMA,
                    compression="zstd",
                    use_dictionary=True,
                )
                try:
                    for physical_row_number, source_row in enumerate(
                        worksheet.iter_rows(values_only=True), start=1
                    ):
                        values = tuple(source_row)
                        if header_values is None:
                            if _is_empty_row(values):
                                continue
                            header_values = list(values)
                            while header_values and header_values[-1] is None:
                                header_values.pop()
                            headers = [str(value) for value in header_values]
                            if headers != verified_headers:
                                raise ValueError(
                                    f"Unexpected headers in worksheet {worksheet.title!r}: {headers!r}"
                                )
                            continue
                        if _is_empty_row(values):
                            continue
                        if len(values) < len(headers):
                            values = values + (None,) * (len(headers) - len(values))
                        elif len(values) > len(headers):
                            values = values[: len(headers)]
                        batch.append(
                            _record_from_source(
                                values,
                                headers,
                                field_map,
                                source_manifest["snapshot_id"],
                                worksheet.title,
                                physical_row_number,
                            )
                        )
                        row_count += 1
                        if len(batch) >= batch_size:
                            writer.write_table(
                                pa.Table.from_pylist(batch, schema=PARQUET_SCHEMA),
                                row_group_size=batch_size,
                            )
                            batch.clear()
                    if batch:
                        writer.write_table(
                            pa.Table.from_pylist(batch, schema=PARQUET_SCHEMA),
                            row_group_size=batch_size,
                        )
                finally:
                    writer.close()

                expected_count = source_sheet_info[worksheet.title]["row_count"]
                if row_count != expected_count:
                    raise ValueError(
                        f"Worksheet {worksheet.title!r} has {row_count} converted rows; "
                        f"source manifest records {expected_count}"
                    )
                metadata = pq.ParquetFile(part_path).metadata
                if metadata.num_rows != row_count:
                    raise ValueError(f"Parquet footer row count mismatch for {worksheet.title!r}")
                file_entries.append(
                    {
                        "path": part_name,
                        "source_sheet": worksheet.title,
                        "row_count": row_count,
                        "file_size_bytes": part_path.stat().st_size,
                        "sha256": sha256_file(str(part_path)),
                    }
                )
        finally:
            workbook.close()

        total_rows = sum(item["row_count"] for item in file_entries)
        if total_rows != source_manifest["total_source_row_count"]:
            raise ValueError("Converted total row count does not match source manifest")
        conversion_manifest: dict[str, Any] = {
            "conversion_version": CONVERSION_VERSION,
            "snapshot_id": source_manifest["snapshot_id"],
            "source_sha256": source_manifest["sha256"],
            "source_file_size_bytes": source_manifest["file_size_bytes"],
            "source_manifest_sha256": sha256_file(str(source_manifest_path or workbook_path.parent / "source_manifest.json")),
            "mapping_path": str(mapping_path),
            "mapping_sha256": mapping_sha,
            "row_id_definition": "sha256(UTF-8 JSON array [snapshot_id, source_sheet, one-based physical Excel row number])",
            "batch_size": batch_size,
            "compression": "zstd",
            "source_records_filtered": 0,
            "worksheet_names": expected_sheet_names,
            "files": file_entries,
            "total_source_row_count": total_rows,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        (staging_dir / "conversion_manifest.json").write_text(
            json.dumps(conversion_manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        if snapshot_dir.exists():
            raise FileExistsError(f"Staged snapshot appeared during conversion: {snapshot_dir}")
        os.rename(staging_dir, snapshot_dir)
    return snapshot_dir, conversion_manifest, True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--output-root", type=Path, default=Path("data/staged"))
    parser.add_argument("--batch-size", type=int, default=8192)
    args = parser.parse_args()
    path, manifest, created = convert_workbook(
        args.workbook,
        output_root=args.output_root,
        source_manifest_path=args.source_manifest,
        mapping_path=args.mapping,
        batch_size=args.batch_size,
    )
    print(
        json.dumps(
            {"created": created, "snapshot_dir": str(path), **manifest},
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
