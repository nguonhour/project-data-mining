"""Create a three-window PB09 fixture in an isolated test warehouse."""

import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.load.publish import initialize
from pipeline.source.canonical import PARQUET_SCHEMA, make_row_id


def setup(root):
    if not os.environ.get("PB07_PROJECT", "").startswith("retailinsight-pb09-test-"):
        raise ValueError("Use a dedicated retailinsight-pb09-test-* warehouse")
    root.mkdir(parents=True)
    seed = b"RetailInsight PB09 deterministic three-window fixture"
    snapshot = sha256(seed).hexdigest()
    first, last, end = (date(2012, 1, day) for day in (1, 3, 4))
    source = {
        "snapshot_id": snapshot, "sha256": snapshot, "source_url": "https://example.invalid/pb09-fixture",
        "original_filename": "pb09-fixture", "file_size_bytes": len(seed),
        "acquisition_timestamp_utc": datetime(2012, 1, 1, tzinfo=timezone.utc).isoformat(),
        "total_source_row_count": 5,
    }

    def row(day, number, invoice, stock_code, quantity, price, customer=None):
        return {
            "row_id": make_row_id(snapshot, "Fixture", number), "snapshot_id": snapshot,
            "source_sheet": "Fixture", "source_row_number": number,
            "invoice_no": invoice, "stock_code": stock_code, "description": "Fixture product",
            "quantity": quantity, "invoice_date": datetime.combine(day, datetime.min.time()),
            "unit_price": Decimal(price), "customer_id": customer, "country": "United Kingdom",
            "source_values_json": "{}",
        }

    days = {
        first: [row(first, 2, "I100", "85123A", 2, "10.1234"),
                row(first, 3, "C100", "85123A", -1, "3.0000", "1001"),
                row(first, 4, "I101", "BANK CHARGES", 1, "5.0000"),
                row(first, 5, "I102", "85123A", None, "1.0000")],
        last: [row(last, 6, "I103", "85123A", 1, "1.5000")],
    }
    files = []
    partitions = root / "event_partitions"
    for day, rows in days.items():
        path = partitions / f"event_date={day}/part-0.parquet"
        path.parent.mkdir(parents=True)
        pq.write_table(pa.Table.from_pylist(rows, schema=PARQUET_SCHEMA), path)
        body = path.read_bytes()
        files.append({"path": path.relative_to(partitions).as_posix(), "event_date": str(day),
                      "row_count": len(rows), "file_size_bytes": len(body), "sha256": sha256(body).hexdigest()})
    manifest = {
        "snapshot_id": snapshot, "dated_partitions": {str(day): len(rows) for day, rows in days.items()},
        "invalid_date_row_count": 0, "source_row_count": 5, "files": files,
    }
    (root / "source_manifest.json").write_text(json.dumps(source))
    (partitions / "partition_manifest.json").write_text(json.dumps(manifest))
    initialize(SimpleNamespace(snapshot=source, first=first, end=end))
    print(json.dumps({"fixture": str(root.resolve()), "snapshot_id": snapshot}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    setup(parser.parse_args().root)
