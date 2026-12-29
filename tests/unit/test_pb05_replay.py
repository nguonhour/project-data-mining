import hashlib
import json
from datetime import date, datetime
from pathlib import Path
import tempfile
import unittest
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.replay.partition_events import digest, partition
from pipeline.replay.simulate import Replay, batch_window

SNAPSHOT = "a" * 64


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.manifest_path = self.root / "manifest.json"
        self.state = self.root / "simulation.sqlite"
        self.manifest = {
            "snapshot_id": SNAPSHOT, "dated_partitions": {"2010-01-01": 2, "2010-01-03": 1},
            "invalid_date_row_count": 1, "source_row_count": 4,
        }
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.replay = Replay(self.manifest_path, self.state)

    def test_window_identity(self):
        first = batch_window(SNAPSHOT, date(2010, 1, 1))
        second = batch_window(SNAPSHOT, date(2010, 1, 2))
        key = f'["{SNAPSHOT}","2010-01-01T00:00:00","2010-01-02T00:00:00"]'.encode()
        self.assertEqual(first["batch_id"], hashlib.sha256(key).hexdigest())
        self.assertEqual(first["window_end"], second["window_start"])
        self.assertNotEqual(first["batch_id"], second["batch_id"])
        self.assertNotEqual(first["batch_id"], batch_window("b" * 64, date(2010, 1, 1))["batch_id"])

    def test_failure_retry_and_duplicate_run(self):
        failure = self.replay.step("run-1", error="fixture failure")
        self.assertEqual(failure["outcome"], "failed")
        self.assertEqual(failure["next_window_start"], "2010-01-01")
        self.assertEqual(self.replay.step("run-1")["outcome"], "duplicate_run")

        reopened = Replay(self.manifest_path, self.state)
        success = reopened.step("run-2")
        self.assertEqual(success["outcome"], "simulated_success")
        self.assertEqual(success["next_window_start"], "2010-01-02")
        first, second = failure["attempt"], success["attempt"]
        self.assertEqual(first["batch_id"], second["batch_id"])
        self.assertNotEqual(UUID(first["attempt_id"]), UUID(second["attempt_id"]))
        self.assertEqual(reopened.step("run-2")["outcome"], "duplicate_run")
        self.assertEqual(reopened.finish(second["attempt_id"])["outcome"], "duplicate_finish")
        self.assertEqual(len(reopened.status()["attempts"]), 2)

    def test_empty_window_and_exhaustion(self):
        self.replay.step("first")
        empty = self.replay.step("empty")
        self.assertEqual(empty["attempt"]["expected_rows"], 0)
        self.assertEqual(empty["next_window_start"], "2010-01-03")
        last = self.replay.step("last")
        self.assertEqual(last["attempt"]["expected_rows"], 1)
        self.assertTrue(last["exhausted"])
        self.assertEqual(last["next_window_start"], "2010-01-04")
        self.assertEqual(self.replay.step("extra")["outcome"], "exhausted")
        self.assertEqual(len(self.replay.status()["attempts"]), 3)

    def test_active_attempt_blocks_overlap_and_can_be_recovered(self):
        running = self.replay.reserve("interrupted")
        reopened = Replay(self.manifest_path, self.state)
        self.assertEqual(reopened.step("other")["outcome"], "busy")
        reopened.finish(running["attempt"]["attempt_id"], error="confirmed abandoned")
        self.assertEqual(reopened.step("other")["outcome"], "simulated_success")

    def test_all_invalid_source_is_exhausted(self):
        self.manifest.update(dated_partitions={}, invalid_date_row_count=4)
        self.manifest_path.write_text(json.dumps(self.manifest))
        replay = Replay(self.manifest_path, self.root / "all-invalid.sqlite")
        self.assertEqual(replay.step("any")["outcome"], "exhausted")
        self.assertEqual(replay.status()["attempts"], [])

    def test_cannot_reuse_checkpoint_with_different_manifest(self):
        self.manifest["snapshot_id"] = "b" * 64
        self.manifest_path.write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError, "different partition manifest"):
            Replay(self.manifest_path, self.state)


class PartitionTests(unittest.TestCase):
    def test_midnight_and_invalid_rows_reconcile_and_reuse(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "part-01.parquet"
            table = pa.table({
                "row_id": ["r1", "r2", "r3", "r4"],
                "invoice_date": pa.array([
                    datetime(2010, 1, 1, 23, 59, 59, 999000), datetime(2010, 1, 2),
                    None, datetime(2010, 1, 2, 23, 59),
                ], type=pa.timestamp("ms")),
                "source_values_json": ["a", "b", "invalid timestamp", "d"],
            })
            pq.write_table(table, source)
            manifest_path = root / "conversion_manifest.json"
            manifest_path.write_text(json.dumps({
                "snapshot_id": SNAPSHOT, "total_source_row_count": 4,
                "files": [{"path": source.name, "row_count": 4, "sha256": digest(source),
                           "file_size_bytes": source.stat().st_size}],
            }))
            manifest, created = partition(manifest_path)
            self.assertTrue(created)
            self.assertEqual(manifest["dated_partitions"], {"2010-01-01": 1, "2010-01-02": 2})
            self.assertEqual(manifest["invalid_date_row_count"], 1)
            output = root / "event_partitions"
            observed = {}
            for entry in manifest["files"]:
                records = pq.ParquetFile(output / entry["path"]).read().to_pylist()
                for row in records:
                    stamp = row["invoice_date"]
                    self.assertEqual(entry["event_date"], stamp.date().isoformat() if stamp else None)
                    observed[row["row_id"]] = row
            self.assertEqual(list(sorted(observed.values(), key=lambda row: row["row_id"])), table.to_pylist())
            self.assertEqual(partition(manifest_path), (manifest, False))
            output_file = output / manifest["files"][0]["path"]
            with output_file.open("ab") as stream:
                stream.write(b"corrupt")
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                partition(manifest_path)
