"""Airflow task adapter for the local PB05/PB06/PB08 pipeline."""

import argparse
from contextlib import contextmanager
from datetime import date, datetime, timezone
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter
from uuid import uuid4

from pipeline.load import artifacts, publish as warehouse
from pipeline.replay.simulate import batch_window
from pipeline.source.canonical import PARQUET_SCHEMA

ROOT = Path(__file__).resolve().parents[2]
FAULTS = ("none", "transform", "before_and_after")
SPARK_ENTRY = """
import json, sys
from datetime import date
from pathlib import Path
from pipeline.transform.pb06_transform import run
day, snapshot, partition, output, attempt = sys.argv[1:]
print(json.dumps(run(date.fromisoformat(day), snapshot_id=snapshot, partition_root=Path(partition),
                     output_root=Path(output), attempt_id=attempt)))
"""


def store(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2) + "\n")
    temp.replace(path)


def checkpoint():
    raw = warehouse.sql("""
        SELECT json_build_object('snapshot_id',s.snapshot_id,'day',p.next_window_start,
            'first',s.first_event_date,'end',s.end_event_date,'exhausted',p.exhausted,
            'source_url',s.source_url,'source_file',s.source_file,'size_bytes',s.size_bytes,
            'acquired_at',s.acquired_at)
        FROM retail_control.source_snapshot s JOIN retail_control.replay_checkpoint p USING(snapshot_id)
        WHERE s.is_active;
    """)
    if not raw:
        raise RuntimeError("No active initialized warehouse snapshot")
    return json.loads(raw)


class Replay:
    def __init__(self, run_id, fault="none"):
        self.run_id = run_id
        self.process_seconds = perf_counter()
        self.fault = fault
        self.project = os.environ.get("PB07_PROJECT", "retailinsight-pb08")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", self.project):
            raise ValueError("Invalid warehouse project name")
        self.fixture = os.environ.get("PB09_FIXTURE_ROOT")
        if (self.fixture or fault != "none") and not (
            self.fixture and self.project.startswith("retailinsight-pb09-test-")
        ):
            raise ValueError("Fixtures and injected failures require an isolated PB09 test warehouse")
        self.root = ROOT / "data/attempts/pb09" / self.project
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / (sha256(run_id.encode()).hexdigest() + ".json")
        self.claim = self.root / "owner.json"
        self.data = {}

    @contextmanager
    def lock(self):
        with (self.root / "journal.lock").open("a") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            if self.state_path.exists():
                self.data = json.loads(self.state_path.read_text())
            else:
                self.data = {"run_id": self.run_id, "project": self.project, "fault": self.fault, "events": []}
            if self.data["fault"] != self.fault:
                raise RuntimeError("Cannot change injected faults for a saved run")
            yield

    def save(self):
        store(self.state_path, self.data)

    def record(self, task, status, **details):
        self.data["events"].append({
            "task": task, "status": status, "time": datetime.now(timezone.utc).isoformat(),
            "seconds": round(perf_counter() - self.process_seconds, 3), **details,
        })
        self.save()

    def select_batch(self):
        if "selection" not in self.data:
            snapshot = checkpoint()
            snapshot_id = snapshot["snapshot_id"]
            if not re.fullmatch(r"[0-9a-f]{64}", snapshot_id):
                raise RuntimeError("Invalid registered snapshot identifier")
            day = date.fromisoformat(snapshot["day"])
            self.data["selection"] = snapshot | (
                {} if snapshot["exhausted"] else batch_window(snapshot_id, day)
            )
            self.save()
        return self.data["selection"]

    def reserve_batch(self):
        selection = self.data["selection"]
        if self.claim.exists():
            owner = json.loads(self.claim.read_text())
            if owner["run_id"] != self.run_id:
                raise RuntimeError("Warehouse already has a local replay owner; inspect its journal")
        self.inspect_window()
        store(self.claim, {"run_id": self.run_id, "batch_id": selection["batch_id"]})
        if "attempt_id" not in self.data:
            self.new_attempt()
        return {"batch_id": selection["batch_id"], "attempt_id": self.data["attempt_id"]}

    def new_attempt(self):
        self.data["attempt_id"] = str(uuid4())
        self.data.pop("manifest_sha256", None)
        self.save()

    def inspect_window(self):
        selection = self.data["selection"]
        current = checkpoint()
        if current["snapshot_id"] != selection["snapshot_id"]:
            raise RuntimeError("Assigned snapshot differs from current warehouse snapshot")
        if current["day"] != selection["day"] or current["exhausted"]:
            if self.committed() is None:
                raise RuntimeError("Assigned window is no longer the next warehouse window")

    def source_paths(self):
        snapshot = self.data["selection"]["snapshot_id"]
        if self.fixture:
            root = Path(self.fixture).resolve()
            return root / "source_manifest.json", root / "event_partitions/partition_manifest.json"
        return (ROOT / f"data/raw/{snapshot}/source_manifest.json",
                ROOT / f"data/staged/{snapshot}/event_partitions/partition_manifest.json")

    def manifest_path(self):
        return self.root / "outputs" / self.data["selection"]["batch_id"] / self.data["attempt_id"] / "output_manifest.json"

    def validate_input(self):
        selected = self.data["selection"]
        source_path, partition_path = self.source_paths()
        source, _ = artifacts.json_file(source_path)
        manifest, checksum = artifacts.json_file(partition_path)
        day = selected["day"]
        counts = manifest["dated_partitions"]
        if not (source["snapshot_id"] == source["sha256"] == manifest["snapshot_id"] == selected["snapshot_id"]
                and source["source_url"] == selected["source_url"]
                and source["original_filename"] == selected["source_file"]
                and source["file_size_bytes"] == selected["size_bytes"]
                and datetime.fromisoformat(source["acquisition_timestamp_utc"]) == datetime.fromisoformat(selected["acquired_at"])
                and sum(counts.values()) + manifest["invalid_date_row_count"]
                == manifest["source_row_count"] == source["total_source_row_count"]
                and min(counts) == selected["first"]
                and date.fromisoformat(max(counts)).toordinal() + 1 == date.fromisoformat(selected["end"]).toordinal()):
            raise ValueError("Partition manifest or source metadata disagrees with registered snapshot")
        if self.data.get("partition_sha256", checksum) != checksum:
            raise ValueError("Partition manifest changed after run assignment")
        root = partition_path.parent
        folder = f"event_date={day}"
        entries = [entry for entry in manifest["files"] if entry["event_date"] == day]
        names = [entry["path"] for entry in entries]
        if sorted(names) != sorted(p.relative_to(root).as_posix() for p in (root / folder).glob("*.parquet")):
            raise ValueError("Input partition file inventory mismatch")
        count = 0
        for entry in entries:
            file = artifacts.read_checked(root / entry["path"], entry, "file_size_bytes")
            if not file.schema_arrow.equals(PARQUET_SCHEMA, check_metadata=False):
                raise ValueError("Input partition has a noncanonical schema")
            if file.metadata.num_rows != entry["row_count"]:
                raise ValueError("Input partition footer differs from manifest")
            for batch in file.iter_batches(columns=["invoice_date"]):
                if any(value is None or str(value.date()) != day for value in batch[0].to_pylist()):
                    raise ValueError("Input partition contains a timestamp outside the assigned day")
            count += file.metadata.num_rows
        if count != counts.get(day, 0):
            raise ValueError("Input partition row count differs from manifest")
        self.data["partition_sha256"] = checksum
        self.save()
        return {"input_rows": count, "partition_sha256": checksum, "partition_files": len(entries)}

    def spark_transform(self):
        if self.fault == "transform":
            raise RuntimeError("PB09 injected Spark task failure before execution")
        self.inspect_window()
        path = self.manifest_path()
        if not path.exists() and path.parent.exists():
            # Retain incomplete artifacts for inspection and allocate a new attempt.
            self.new_attempt()
            path = self.manifest_path()
        if not path.exists():
            result = subprocess.run(
                [str(ROOT / ".venv-pb06/bin/python"), "-c", SPARK_ENTRY, self.data["selection"]["day"],
                 self.data["selection"]["snapshot_id"], str(self.source_paths()[1].parent),
                 str(self.root / "outputs"), self.data["attempt_id"]],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            if result.stderr:
                print(result.stderr, file=sys.stderr, flush=True)
            if result.returncode:
                raise RuntimeError(f"PySpark exited with status {result.returncode}")
        manifest, checksum = artifacts.json_file(path)
        if manifest["source_partition_manifest_sha256"] != self.data["partition_sha256"]:
            raise ValueError("Spark output references a different input manifest")
        if self.data.get("manifest_sha256", checksum) != checksum:
            raise ValueError("Attempt manifest changed after Spark")
        self.data["manifest_sha256"] = checksum
        self.save()
        return {"attempt_id": self.data["attempt_id"], "spark_seconds": manifest["runtime_seconds"]}

    def verified(self):
        return artifacts.validate(self.manifest_path(), self.data["manifest_sha256"], *self.source_paths())

    def verify_outputs(self):
        attempt = self.verified()
        return {"input_rows": attempt.manifest["input_rows"], "accepted_rows": len(attempt.rows),
                "quarantined_rows": attempt.manifest["quarantined_rows"], "signed_amount": str(attempt.amount)}

    def attempt_state(self):
        return warehouse.sql("SELECT state FROM retail_control.etl_attempt WHERE attempt_id=:'attempt';",
                             {"attempt": self.data["attempt_id"]})

    def replace_failed_attempt(self):
        if self.attempt_state() == "FAILED":
            previous = self.data["attempt_id"]
            self.new_attempt()
            self.record("retry_attempt", "reserved", previous_attempt=previous, attempt_id=self.data["attempt_id"])
        if "manifest_sha256" not in self.data:
            self.validate_input()
            self.spark_transform()
            self.verify_outputs()

    def stage_warehouse(self):
        self.replace_failed_attempt()
        return warehouse.stage(self.verified(), self.run_id)

    def publish_batch(self):
        self.replace_failed_attempt()
        # A resumed retry with a new attempt must pass the ordinary staging gate.
        if self.attempt_state() not in {"STAGED", "COMMITTED"}:
            self.stage_warehouse()
        before = self.fault == "before_and_after" and not self.data.get("before_injected")
        if before:
            self.data["before_injected"] = True
            self.save()
        result = warehouse.publish(self.verified(), self.run_id, fail_before_commit=before)
        if self.fault == "before_and_after" and not self.data.get("after_injected"):
            self.data["after_injected"] = True
            self.record("publish_batch", "committed_before_lost_acknowledgement", result=result)
            raise RuntimeError("PB09 injected orchestration failure after successful warehouse commit")
        committed = self.committed()
        if committed is None:
            raise RuntimeError("No matching durable publication after PB08 returned")
        return result | {"warehouse": committed}

    def committed(self):
        if not self.data.get("manifest_sha256"):
            return None
        raw = warehouse.sql("""
            SELECT json_build_object('batch_id',b.batch_id,'attempt_id',a.attempt_id,'batch_state',b.state,
                'attempt_state',a.state,'input_rows',a.input_rows,'accepted_rows',a.accepted_rows,
                'quarantined_rows',a.quarantined_rows,'signed_amount',a.accepted_signed_amount::text,
                'staged_rows',(SELECT count(*) FROM retail_stage.accepted_line WHERE attempt_id=a.attempt_id),
                'fact_rows',(SELECT count(*) FROM retail_dw.fact_sales WHERE attempt_id=a.attempt_id),
                'fact_amount',(SELECT coalesce(sum(sales_amount),0)::numeric(38,4)::text
                               FROM retail_dw.fact_sales WHERE attempt_id=a.attempt_id),
                'checkpoint',p.next_window_start,'exhausted',p.exhausted)
            FROM retail_control.etl_batch b JOIN retail_control.etl_attempt a ON a.attempt_id=b.committed_attempt_id
            JOIN retail_control.replay_checkpoint p USING (snapshot_id)
            WHERE b.batch_id=:'batch' AND a.attempt_id=:'attempt' AND a.manifest_sha256=:'checksum'
              AND a.airflow_run_id=:'run' AND a.state='COMMITTED' AND b.state='COMMITTED';
        """, {"batch": self.data["selection"]["batch_id"], "attempt": self.data["attempt_id"],
              "checksum": self.data["manifest_sha256"], "run": self.run_id})
        if not raw:
            return None
        info = json.loads(raw)
        if not (info["accepted_rows"] == info["fact_rows"] == info["staged_rows"]
                and info["signed_amount"] == info["fact_amount"]
                and info["checkpoint"] >= self.data["selection"]["window_end"][:10]):
            raise RuntimeError("Committed batch reconciliation or checkpoint verification failed")
        return info

    def report_run(self, confirmed):
        exhausted = self.data.get("selection", {}).get("exhausted", False)
        committed = None if exhausted else self.committed()
        if self.claim.exists() and json.loads(self.claim.read_text())["run_id"] == self.run_id:
            self.claim.unlink()
        if not confirmed or not (exhausted or committed):
            self.record("report_run", "failed", warehouse=committed)
            raise RuntimeError("Replay did not reach confirmed success; inspect journal and warehouse")
        return {"outcome": "exhausted" if exhausted else "committed", "warehouse": committed,
                "journal": str(self.state_path)}

    def execute(self, task, confirmed):
        with self.lock():
            try:
                if task == "report_run":
                    result = self.report_run(confirmed)
                elif task != "select_batch" and self.data["selection"]["exhausted"]:
                    result = {"outcome": "exhausted"}
                else:
                    result = getattr(self, task)()
            except Exception as error:
                details = {"error": str(error)[:1500], "attempt_id": self.data.get("attempt_id")}
                try:
                    details["checkpoint"] = checkpoint()["day"]
                except Exception:
                    pass
                self.record(task, "failed", **details)
                raise
            self.record(task, "success", result=result)
            return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("select_batch", "reserve_batch", "validate_input", "spark_transform",
                                        "verify_outputs", "stage_warehouse", "publish_batch", "report_run"))
    parser.add_argument("run_id")
    parser.add_argument("--fault", choices=FAULTS, default="none")
    parser.add_argument("--confirmed", action="store_true")
    args = parser.parse_args()
    print(json.dumps(Replay(args.run_id, args.fault).execute(args.task, args.confirmed)))


if __name__ == "__main__":
    main()
