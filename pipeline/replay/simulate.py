"""Simulate historical replay locally. This database is not a warehouse checkpoint."""

import argparse
from contextlib import closing, contextmanager
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

DAY = timedelta(days=1)


def batch_window(snapshot_id, day):
    """Use the source's timezone-naive calendar and an exclusive midnight end."""
    start = datetime.combine(day, time.min).isoformat()
    end = datetime.combine(day + DAY, time.min).isoformat()
    key = json.dumps([snapshot_id, start, end], separators=(",", ":")).encode("utf-8")
    return {
        "batch_id": hashlib.sha256(key).hexdigest(),
        "snapshot_id": snapshot_id,
        "window_start": start,
        "window_end": end,
    }


class Replay:
    """Persist a single manifest's local simulation and one active attempt."""

    def __init__(self, manifest, state_path):
        raw = manifest.read_bytes()
        self.manifest = json.loads(raw)
        self.state_path = state_path
        self.snapshot = self.manifest["snapshot_id"]
        self.counts = self.manifest["dated_partitions"]
        self.first = min((date.fromisoformat(day) for day in self.counts), default=None)
        self.end = max(date.fromisoformat(day) for day in self.counts) + DAY if self.first else None
        if sum(self.counts.values()) + self.manifest["invalid_date_row_count"] != self.manifest["source_row_count"]:
            raise ValueError("Partition manifest does not reconcile")
        state_path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS checkpoint (singleton INTEGER PRIMARY KEY CHECK (singleton=1),"
                " manifest_hash TEXT NOT NULL, next_day TEXT)"
            )
            db.execute("""
                CREATE TABLE IF NOT EXISTS attempt (
                    attempt_id TEXT PRIMARY KEY, run_id TEXT NOT NULL UNIQUE,
                    batch_id TEXT NOT NULL, snapshot_id TEXT NOT NULL,
                    window_start TEXT NOT NULL, window_end TEXT NOT NULL,
                    expected_rows INTEGER NOT NULL, status TEXT NOT NULL,
                    started_at TEXT NOT NULL, finished_at TEXT, error TEXT
                )
            """)
            identity = hashlib.sha256(raw).hexdigest()
            db.execute("INSERT OR IGNORE INTO checkpoint VALUES (1, ?, ?)",
                       (identity, self.first.isoformat() if self.first else None))
            if db.execute("SELECT manifest_hash FROM checkpoint").fetchone()[0] != identity:
                raise ValueError("Simulation state belongs to a different partition manifest")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.state_path)) as db:
            db.row_factory = sqlite3.Row
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db

    def _status(self, db):
        next_day = db.execute("SELECT next_day FROM checkpoint").fetchone()[0]
        return {
            "next_window_start": next_day,
            "exhausted": next_day is None or date.fromisoformat(next_day) >= self.end,
        }

    def status(self):
        with self.transaction() as db:
            return {**self._status(db), "attempts": [
                dict(row) for row in db.execute("SELECT * FROM attempt ORDER BY rowid")
            ]}

    def reserve(self, run_id):
        """Reserve the next window. Duplicate invocations of a run are read-only."""
        if not run_id.strip():
            raise ValueError("run_id is required")
        with self.transaction() as db:
            existing = db.execute("SELECT * FROM attempt WHERE run_id=?", (run_id,)).fetchone()
            if existing:
                return {"outcome": "duplicate_run", "attempt": dict(existing), **self._status(db)}
            active = db.execute("SELECT attempt_id FROM attempt WHERE status='running'").fetchone()
            if active:
                return {"outcome": "busy", "active_attempt_id": active[0], **self._status(db)}
            status = self._status(db)
            if status["exhausted"]:
                return {"outcome": "exhausted", **status}
            day = status["next_window_start"]
            item = {
                **batch_window(self.snapshot, date.fromisoformat(day)),
                "attempt_id": str(uuid4()),
                "run_id": run_id,
                "expected_rows": self.counts.get(day, 0),
                "status": "running",
                "started_at": datetime.now(timezone.utc).isoformat(),
                "finished_at": None,
                "error": None,
            }
            db.execute("""
                INSERT INTO attempt VALUES (:attempt_id, :run_id, :batch_id, :snapshot_id,
                    :window_start, :window_end, :expected_rows, :status, :started_at, :finished_at, :error)
            """, item)
            return {"outcome": "reserved", "attempt": item, **status}

    def finish(self, attempt_id, *, error=None):
        """Record a local simulated success or failure once per reservation."""
        with self.transaction() as db:
            row = db.execute("SELECT * FROM attempt WHERE attempt_id=?", (attempt_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown attempt")
            item = dict(row)
            if item["status"] != "running":
                return {"outcome": "duplicate_finish", "attempt": item, **self._status(db)}
            if self._status(db)["next_window_start"] != item["window_start"][:10]:
                raise ValueError("Attempt window no longer matches the simulation checkpoint")
            item.update(
                status="failed" if error is not None else "simulated_success",
                finished_at=datetime.now(timezone.utc).isoformat(),
                error=error,
            )
            db.execute(
                "UPDATE attempt SET status=:status, finished_at=:finished_at, error=:error "
                "WHERE attempt_id=:attempt_id", item
            )
            if error is None:
                db.execute("UPDATE checkpoint SET next_day=?", (item["window_end"][:10],))
            return {"outcome": item["status"], "attempt": item, **self._status(db)}

    def step(self, run_id, *, error=None):
        reservation = self.reserve(run_id)
        if reservation["outcome"] != "reserved":
            return reservation
        return self.finish(reservation["attempt"]["attempt_id"], error=error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partition_manifest", type=Path)
    parser.add_argument("--state", required=True, type=Path, help="Local SQLite simulation file under data/attempts/")
    actions = parser.add_subparsers(dest="command", required=True)
    step = actions.add_parser("step")
    step.add_argument("--run-id", required=True)
    step.add_argument("--fail", metavar="REASON")
    actions.add_parser("status")
    recover = actions.add_parser("fail-attempt", help="Release a confirmed abandoned simulation attempt")
    recover.add_argument("attempt_id")
    recover.add_argument("reason")
    args = parser.parse_args()
    replay = Replay(args.partition_manifest, args.state)
    if args.command == "step":
        result = replay.step(args.run_id, error=args.fail)
    elif args.command == "fail-attempt":
        result = replay.finish(args.attempt_id, error=args.reason)
    else:
        result = replay.status()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
