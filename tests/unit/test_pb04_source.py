"""Fixture checks for canonical conversion, preservation, and profiling rules."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
import pyarrow.parquet as pq

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT / "pipeline" / "source"))
from convert_workbook import convert_workbook  # noqa: E402
from canonical import make_row_id  # noqa: E402
from profile_parquet import profile_parquet  # noqa: E402

MAPPING_PATH = REPOSITORY_ROOT / "config" / "source_column_mapping.json"
HEADERS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


class PB04SourceFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="retailinsight-pb04-test-")
        self.root = Path(self.temp.name)
        self.workbook_path = self.root / "fixture.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Fixture"
        sheet.append(HEADERS)
        first_sale = ["INV-1", "P-1", "Widget", 2, datetime(2010, 12, 1, 10, 0), 2.5, 1001, "UK"]
        sheet.append(first_sale)
        sheet.append(first_sale)
        sheet.append(["C-2", "P-2", "Returned", -1, datetime(2010, 12, 1, 11, 0), 4.0, None, "UK"])
        sheet.append([None] * len(HEADERS))
        sheet.append(["INV-3", "P-3", "Bad row", "not-int", "bad-date", "bad-price", None, None])
        workbook.save(self.workbook_path)
        workbook.close()

        source_hash = hashlib.sha256(self.workbook_path.read_bytes()).hexdigest()
        self.source_manifest_path = self.root / "source_manifest.json"
        self.source_manifest_path.write_text(
            json.dumps(
                {
                    "snapshot_id": source_hash,
                    "sha256": source_hash,
                    "file_size_bytes": self.workbook_path.stat().st_size,
                    "worksheet_names": ["Fixture"],
                    "worksheets": [{"name": "Fixture", "row_count": 4}],
                    "total_source_row_count": 4,
                }
            ),
            encoding="utf-8",
        )
        mapping = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
        mapping["verified_snapshot_id"] = source_hash
        self.fixture_mapping_path = self.root / "mapping.json"
        self.fixture_mapping_path.write_text(json.dumps(mapping), encoding="utf-8")
        self.snapshot_id = source_hash

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_conversion_preserves_rows_and_is_idempotent(self) -> None:
        original_hash = hashlib.sha256(self.workbook_path.read_bytes()).hexdigest()
        output, manifest, created = convert_workbook(
            self.workbook_path,
            output_root=self.root / "staged",
            source_manifest_path=self.source_manifest_path,
            mapping_path=self.fixture_mapping_path,
            batch_size=2,
        )
        self.assertTrue(created)
        self.assertEqual(manifest["total_source_row_count"], 4)
        self.assertEqual(manifest["source_records_filtered"], 0)
        parquet_path = output / "part-01.parquet"
        self.assertEqual(pq.ParquetFile(parquet_path).metadata.num_rows, 4)
        table = pq.read_table(parquet_path)
        records = table.to_pylist()
        self.assertEqual([row["source_row_number"] for row in records], [2, 3, 4, 6])
        self.assertEqual(records[0]["row_id"], make_row_id(self.snapshot_id, "Fixture", 2))
        self.assertNotEqual(records[0]["row_id"], records[1]["row_id"])
        self.assertEqual(json.loads(records[-1]["source_values_json"])["Quantity"], "not-int")
        self.assertEqual(records[-1]["quantity"], None)
        self.assertEqual(json.loads(records[-1]["source_values_json"])["InvoiceDate"], "bad-date")
        self.assertEqual(hashlib.sha256(self.workbook_path.read_bytes()).hexdigest(), original_hash)

        output_again, manifest_again, created_again = convert_workbook(
            self.workbook_path,
            output_root=self.root / "staged",
            source_manifest_path=self.source_manifest_path,
            mapping_path=self.fixture_mapping_path,
            batch_size=2,
        )
        self.assertEqual(output_again, output)
        self.assertEqual(manifest_again["snapshot_id"], manifest["snapshot_id"])
        self.assertFalse(created_again)

    def test_profile_reports_duplicates_invalid_values_and_reconciliation(self) -> None:
        output, _, _ = convert_workbook(
            self.workbook_path,
            output_root=self.root / "staged",
            source_manifest_path=self.source_manifest_path,
            mapping_path=self.fixture_mapping_path,
            batch_size=2,
        )
        profile_dir, profile, quality, created = profile_parquet(
            output / "conversion_manifest.json",
            profiles_root=self.root / "profiles",
            batch_size=2,
        )
        self.assertTrue(created)
        self.assertEqual(profile["total_records"], 4)
        self.assertEqual(profile["column_count"], 13)
        self.assertEqual(profile["distinct_counts"]["invoices"], 3)
        self.assertEqual(profile["potential_duplicates"]["groups"], 1)
        self.assertEqual(profile["potential_duplicates"]["rows_in_groups"], 2)
        self.assertEqual(profile["potential_duplicates"]["excess_duplicate_candidates"], 1)
        self.assertEqual(profile["invoice_timestamp"]["invalid_nonmissing_count"], 1)
        self.assertEqual(profile["numeric_invalid_value_counts"]["quantity"], 1)
        self.assertEqual(profile["numeric_invalid_value_counts"]["unit_price"], 1)
        self.assertEqual(quality["overall_reconciliation_status"], "pass")
        self.assertEqual(next(r for r in quality["rules"] if r["rule_id"] == "DQ12")["status"], "pass")

        profile_dir_again, profile_again, _, created_again = profile_parquet(
            output / "conversion_manifest.json",
            profiles_root=self.root / "profiles",
            batch_size=2,
        )
        self.assertEqual(profile_dir_again, profile_dir)
        self.assertEqual(profile_again["total_records"], 4)
        self.assertFalse(created_again)


if __name__ == "__main__":
    unittest.main()
