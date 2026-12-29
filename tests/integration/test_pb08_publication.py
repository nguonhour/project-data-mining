"""Isolated PostgreSQL integration test using a contiguous three-day snapshot."""

from collections import Counter
from datetime import date, datetime
from decimal import Decimal
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.load.artifacts import (
    ARTIFACT_COLUMNS, CLEAN_TYPES, DQ11, QUARANTINE_TYPES, RULE_VERSION, digest, validate,
)
from pipeline.load.publish import PublicationError, initialize, publish, sql
from pipeline.replay.simulate import batch_window
from pipeline.source.canonical import make_row_id

SNAPSHOT = "a" * 64
FIRST, EMPTY, LAST = (date(2009, 12, n) for n in range(1, 4))


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2))
    return digest(path.read_bytes())


def parquet(path, rows, columns):
    pq.write_table(pa.Table.from_pylist(rows, schema=pa.schema(list(columns.items()))), path)
    return {"path": path.name, "size_bytes": path.stat().st_size, "sha256": digest(path.read_bytes())}


class Fixture:
    def __init__(self, root):
        self.root = root
        self.source = root / "source_manifest.json"
        self.partitions = root / "partition_manifest.json"
        self.rows = {
            FIRST: [
                self.row(FIRST, 2, "100", "85123A", 2, "10.1234", "sale", "", None, None),
                self.row(FIRST, 3, "C100", "85123A", -1, "5.1234", "cancellation", ""),
                self.row(FIRST, 4, "101", "BANK CHARGES", 1, "40.0000", "sale", DQ11),
                self.row(FIRST, 5, "102", "85123A", 1, "8.0000", "sale", None),
                self.row(FIRST, 6, "103", "85123A", -1, "2.0000", "adjustment", "DQ07_ADJUSTMENT_REVIEW"),
                self.row(FIRST, 7, "104", "BANK CHARGES", None, "3.0000", None, f"DQ03_INVALID_NUMERIC,{DQ11}"),
            ],
            EMPTY: [],
            LAST: [self.row(LAST, 8, "105", "85123A", 1, "3.0000", "sale", "")],
        }
        self.inputs = {}
        lineage = {k: CLEAN_TYPES[k] for k in (
            "snapshot_id", "row_id", "source_sheet", "source_row_number", "source_values_json")}
        for day, rows in self.rows.items():
            if not rows:
                continue
            folder = root / f"event_date={day}"
            folder.mkdir()
            info = parquet(folder / "part-0.parquet", rows, lineage)
            relative = f"{folder.name}/{info['path']}"
            self.inputs[day] = {"path": relative, "sha256": info["sha256"], "event_date": str(day),
                                "file_size_bytes": info["size_bytes"], "row_count": len(rows)}
        write_json(self.source, {
            "snapshot_id": SNAPSHOT, "sha256": SNAPSHOT, "original_filename": "fixture.xlsx",
            "file_size_bytes": 1, "source_url": "https://example.invalid/fixture",
            "acquisition_timestamp_utc": "2009-01-01T00:00:00+00:00", "total_source_row_count": 7,
        })
        self.partition_hash = write_json(self.partitions, {
            "snapshot_id": SNAPSHOT, "dated_partitions": {str(FIRST): 6, str(LAST): 1},
            "source_row_count": 7, "invalid_date_row_count": 0, "files": list(self.inputs.values()),
        })

    @staticmethod
    def row(day, number, invoice, code, quantity, price, status, reason, customer="123", country="UK"):
        return {
            "row_id": make_row_id(SNAPSHOT, "Fixture", number), "snapshot_id": SNAPSHOT,
            "source_sheet": "Fixture", "source_row_number": number, "source_values_json": "{}",
            "invoice_no": invoice, "stock_code": code, "description": "Fixture \\.\nline",
            "quantity": quantity, "unit_price": Decimal(price),
            "sales_amount": quantity * Decimal(price) if quantity is not None else None,
            "record_status": status, "is_cancellation": invoice.startswith("C"), "dq_reason": reason,
            "customer_id": customer, "country_name": country, "country": country, "event_date": day,
            "invoice_date": datetime.combine(day, datetime.min.time()), "duplicate_frequency": 1,
        }

    def manifest(self, day):
        window = batch_window(SNAPSHOT, day)
        batch = window["batch_id"]
        attempt = str(uuid4())
        root = self.root / batch / attempt
        clean, quarantine = [], []
        for row in self.rows[day]:
            if row["record_status"] is None:
                quarantine.append(row)
            else:
                clean.append(row | {"batch_id": batch, "attempt_id": attempt})
        for folder in ("clean.parquet", "quarantine.parquet"):
            (root / folder).mkdir(parents=True, exist_ok=True)
        counts = {"input_rows": len(clean) + len(quarantine), "accepted_rows": len(clean),
                  "quarantined_rows": len(quarantine), "reconciled": True}
        identity = {"rule_version": RULE_VERSION, "batch_id": batch, "attempt_id": attempt}
        amount = sum((r["sales_amount"] for r in clean), Decimal("0.0000"))
        quarantine_reasons = Counter(reason for r in quarantine for reason in r["dq_reason"].split(","))
        quarantined_candidates = quarantine_reasons.pop(DQ11, 0)
        accepted_candidates = sum(r["dq_reason"] == DQ11 for r in clean)
        write_json(root / "dq_report.json", identity | counts | {
            "signed_sales_amount": str(amount), "amount_currency": "GBP",
            "accepted_by_record_status": dict(Counter(r["record_status"] for r in clean)),
            "quarantine_reason_counts": dict(quarantine_reasons),
            "dq11_product_code_review": {
                "candidate_rows_accepted": accepted_candidates,
                "candidate_rows_quarantined_by_other_rules": quarantined_candidates,
                "candidate_rows": accepted_candidates + quarantined_candidates,
            },
        })
        files = [{"path": e["path"], "size_bytes": e["file_size_bytes"], "sha256": e["sha256"],
                  "row_count": e["row_count"]} for e in [self.inputs[day]] if e] if day in self.inputs else []
        path = root / "output_manifest.json"
        checksum = write_json(path, identity | counts | {
            "manifest_version": 1, "snapshot_id": SNAPSHOT,
            "window_start_inclusive": window["window_start"], "window_end_exclusive": window["window_end"],
            "source_partition": f"event_date={day}", "source_partition_manifest_sha256": self.partition_hash,
            "verified_input_files": files, "warehouse_staging_columns": ARTIFACT_COLUMNS,
            "clean_files": [parquet(root / "clean.parquet" / "part-0.parquet", clean, CLEAN_TYPES)],
            "quarantine_files": [parquet(root / "quarantine.parquet" / "part-0.parquet", quarantine, QUARANTINE_TYPES)],
        })
        return path, checksum

    def validated(self, day):
        return validate(*self.manifest(day), self.source, self.partitions)


class PublicationTests(unittest.TestCase):
    def test_artifact_rejection(self):
        with TemporaryDirectory() as tmp:
            fixture = Fixture(Path(tmp))
            path, checksum = fixture.manifest(FIRST)
            with self.assertRaisesRegex(ValueError, "manifest SHA-256"):
                validate(path, "0" * 64, fixture.source, fixture.partitions)
            raw = json.loads(path.read_text())
            for field, value, error in (
                ("accepted_rows", 4, "row counts"),
                ("rule_version", "pb06-v1.1.0", "rule version"),
                ("window_end_exclusive", "2009-12-03T00:00:00", "batch identity"),
                ("attempt_id", str(uuid4()), "Attempt path"),
                ("snapshot_id", "b" * 64, "Snapshot identity"),
            ):
                new_hash = write_json(path, raw | {field: value})
                with self.assertRaisesRegex(ValueError, error):
                    validate(path, new_hash, fixture.source, fixture.partitions)
            new_hash = write_json(path, raw)
            artifact = path.parent / "clean.parquet" / "part-0.parquet"
            artifact.write_bytes(artifact.read_bytes() + b"x")
            with self.assertRaisesRegex(ValueError, "size or checksum"):
                validate(path, new_hash, fixture.source, fixture.partitions)

    def test_transactional_replay(self):
        self.assertTrue(os.environ.get("PB07_PROJECT", "").startswith("retailinsight-pb08-test-"))
        self.assertEqual(sql("SELECT count(*) FROM retail_control.source_snapshot;"), "0")
        with TemporaryDirectory() as tmp:
            fixture = Fixture(Path(tmp))
            first, empty, last = (fixture.validated(day) for day in (FIRST, EMPTY, LAST))
            initialize(first)
            self.assertEqual(sql("SELECT next_window_start FROM retail_control.replay_checkpoint;"), str(FIRST))
            with self.assertRaisesRegex(PublicationError, "Unexpected batch window"):
                publish(last, "fixture-out-of-order")
            self.assertEqual(sql("SELECT count(*) FROM retail_control.etl_batch;"), "0")

            with self.assertRaisesRegex(PublicationError, "test failure before commit"):
                publish(first, "fixture-injected-failure", fail_before_commit=True)
            self.assertEqual(sql("""
                SELECT (SELECT count(*) FROM retail_dw.fact_sales),
                       (SELECT count(*) FROM retail_stage.accepted_line),
                       (SELECT count(*) FROM retail_dw.dim_product),
                       (SELECT count(*) FROM retail_dw.dim_date), next_window_start
                FROM retail_control.replay_checkpoint;
            """), "0|0|0|0|2009-12-01")
            self.assertEqual(sql("""
                SELECT b.state,a.state,a.quarantined_rows,b.active_attempt_id IS NULL
                FROM retail_control.etl_attempt a JOIN retail_control.etl_batch b USING(batch_id);
            """), "FAILED|FAILED|1|t")
            with self.assertRaisesRegex(PublicationError, "Attempt ID already used"):
                publish(first, "fixture-reuse-failed-id")

            retry = fixture.validated(FIRST)
            result = publish(retry, "fixture-retry")
            self.assertEqual((result["fact_rows"], result["quarantined_rows"], result["signed_amount"],
                              result["checkpoint_before"], result["checkpoint_after"]),
                             (5, 1, "61.1234", str(FIRST), str(EMPTY)))
            self.assertEqual(sql("""
                SELECT count(*),sum(f.sales_amount), count(*) FILTER (WHERE f.customer_key=0 AND f.country_key=0),
                       count(*) FILTER (WHERE f.customer_key>0 AND f.country_key>0),
                       count(*) FILTER (WHERE f.dq_reason IS NULL)
                FROM retail_dw.fact_sales f JOIN retail_stage.accepted_line s USING (row_id,attempt_id)
                JOIN retail_dw.dim_product p ON p.product_key=f.product_key AND p.stock_code=s.stock_code
                WHERE (f.dq_reason,f.sales_amount,f.source_row_number,f.rule_version)
                   IS NOT DISTINCT FROM (s.dq_reason,s.sales_amount,s.source_row_number,'pb06-v1.2.0'::text);
            """), "5|61.1234|1|4|1")
            self.assertEqual(sql("""
                SELECT dq11_review_status,count(*) FROM retail_dw.v_active_transactions GROUP BY 1 ORDER BY 1;
                SELECT gross_sales_gbp,cancellation_amount_gbp,net_sales_gbp,order_count,
                       identified_customers,cancellation_invoice_count FROM retail_dw.v_daily_sales;
            """), "clear|3\nunknown|1\nunresolved|1\n20.2468|5.1234|15.1234|1|0|1")
            self.assertEqual(publish(retry, "fixture-duplicate")["outcome"], "already_committed")
            with self.assertRaisesRegex(PublicationError, "different artifact"):
                publish(fixture.validated(FIRST), "fixture-conflicting-artifact")
            self.assertEqual(sql("SELECT count(*) FROM retail_dw.fact_sales;"), "5")

            result = publish(empty, "fixture-contiguous-empty")
            self.assertEqual((result["fact_rows"], result["staged_rows"], result["checkpoint_after"]),
                             (0, 0, str(LAST)))
            self.assertTrue(publish(last, "fixture-last-window")["exhausted"])
            self.assertEqual(sql("""
                SELECT next_window_start,exhausted FROM retail_control.replay_checkpoint;
                SELECT state,count(*) FROM retail_control.etl_attempt GROUP BY 1 ORDER BY 1;
                SELECT count(*),sum(sales_amount) FROM retail_dw.fact_sales;
            """), "2009-12-04|t\nCOMMITTED|3\nFAILED|1\n6|64.1234")


if __name__ == "__main__":
    unittest.main()
