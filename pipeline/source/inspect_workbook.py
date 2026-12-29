"""Inspect an Excel workbook without modifying it or loading every cell into memory."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


def _json_value(value: Any) -> Any:
    """Convert an Excel header value to a stable JSON-friendly value."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_workbook(path: Path) -> dict[str, Any]:
    """Return observed worksheet names, headers, and non-empty data row counts."""
    path = path.expanduser().resolve(strict=True)
    workbook = load_workbook(path, read_only=True, data_only=False)
    sheets: list[dict[str, Any]] = []
    try:
        for worksheet in workbook.worksheets:
            headers: list[Any] | None = None
            row_count = 0
            for row in worksheet.iter_rows(values_only=True):
                values = tuple(row)
                if not any(value is not None for value in values):
                    continue
                if headers is None:
                    headers = [_json_value(value) for value in values]
                else:
                    row_count += 1
            sheets.append(
                {
                    "name": worksheet.title,
                    "headers": headers or [],
                    "row_count": row_count,
                }
            )
    finally:
        workbook.close()

    return {
        "worksheet_names": [sheet["name"] for sheet in sheets],
        "worksheets": sheets,
        "total_source_row_count": sum(sheet["row_count"] for sheet in sheets),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path, help="Path to an .xlsx workbook")
    args = parser.parse_args()
    path = args.workbook.expanduser().resolve(strict=True)
    result = {
        "file_size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        **inspect_workbook(path),
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
