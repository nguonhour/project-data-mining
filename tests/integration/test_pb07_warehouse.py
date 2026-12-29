"""Exercise approved DOC-05 on a dedicated, initially empty Compose database."""

import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import unittest
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq

DB = ("bash", "infra/postgres/db.sh")
SCHEMAS = "('retail_control','retail_stage','retail_dw')"
FIXTURE = Path("tests/integration/pb07_fixture.sql")


def db(*args, sql=None, check=True):
    result = subprocess.run(
        (*DB, *args), input=sql, text=True, capture_output=True, check=False
    )
    if check and result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result


def query(sql):
    return db("sql", "-Atq", sql=sql).stdout.strip()


class WarehouseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = os.environ.get("PB07_PROJECT", "")
        if not project.startswith("retailinsight-pb07-"):
            raise RuntimeError("Set PB07_PROJECT to a dedicated retailinsight-pb07-<test name> project")
        if query(f"SELECT count(*) FROM pg_namespace WHERE nspname IN {SCHEMAS};") != "0":
            raise RuntimeError("Integration tests require a fresh verification database")
        migration = db("migrate").stdout
        for version in ("001_initial_schema", "002_dq11_merchandise_metrics"):
            if f"Applying {version}" not in migration:
                raise RuntimeError(f"Expected fresh application of {version}")
        db("seed-dates", "2009-12-01", "2011-12-10")

    def test_catalog(self):
        objects = query(f"""
            SELECT table_schema || '.' || table_name || ':' || table_type
            FROM information_schema.tables WHERE table_schema IN {SCHEMAS};
        """).splitlines()
        expected = {
            "retail_control": ["source_snapshot", "replay_checkpoint", "etl_batch", "etl_attempt"],
            "retail_stage": ["accepted_line"],
            "retail_dw": ["dim_date", "dim_product", "dim_customer", "dim_country", "fact_sales"],
        }
        self.assertEqual(set(objects), {
            f"{schema}.{table}:BASE TABLE" for schema, tables in expected.items() for table in tables
        } | {f"retail_dw.{view}:VIEW" for view in (
            "v_dim_date", "v_active_sales", "v_daily_sales", "v_active_transactions",
        )})
        constraints = query(f"""
            SELECT contype::text || ':' || count(*) || ':' || bool_and(convalidated)
            FROM pg_constraint JOIN pg_namespace n ON n.oid=connamespace
            WHERE nspname IN {SCHEMAS} AND contype IN ('c','f','p','u') GROUP BY contype;
        """).splitlines()
        self.assertEqual(set(constraints), {"c:38:true", "f:13:true", "p:10:true", "u:10:true"})
        indexes = query(f"""
            SELECT c.relname || ':' || i.indisvalid FROM pg_index i
            JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE nspname IN {SCHEMAS};
        """).splitlines()
        self.assertEqual(len(indexes), 26)
        self.assertTrue(all(index.endswith(":true") for index in indexes))
        for index in (
            "one_active_source_snapshot", "fact_sales_snapshot_date_ix",
            "fact_sales_snapshot_product_date_ix", "fact_sales_snapshot_country_date_ix",
            "fact_sales_batch_ix", "etl_attempt_batch_ix",
        ):
            self.assertIn(f"{index}:true", indexes)

    def test_numeric_contract(self):
        result = query(f"""
            SELECT table_name || ':' || column_name || ':' || numeric_precision || ':'
                   || numeric_scale || ':' || is_generated
            FROM information_schema.columns WHERE table_schema IN {SCHEMAS}
            AND table_name IN ('accepted_line','fact_sales','etl_attempt')
            AND column_name IN ('unit_price','sales_amount','accepted_signed_amount');
        """).splitlines()
        self.assertEqual(set(result), {
            "accepted_line:unit_price:18:4:NEVER", "accepted_line:sales_amount:28:4:ALWAYS",
            "fact_sales:unit_price:18:4:NEVER", "fact_sales:sales_amount:28:4:ALWAYS",
            "etl_attempt:accepted_signed_amount:38:4:NEVER",
        })

    def test_seed_and_persistence(self):
        counts = """
            SELECT count(*), min(full_date), max(full_date) FROM retail_dw.dim_date;
            SELECT count(*) FROM retail_dw.dim_customer WHERE customer_key=0 AND customer_id IS NULL;
            SELECT count(*) FROM retail_dw.dim_country WHERE country_key=0 AND country_name IS NULL;
        """
        self.assertEqual(query(counts), "739|2009-12-01|2011-12-09\n1\n1")
        self.assertEqual(db("seed-dates", "2009-12-01", "2011-12-10").stdout.strip(), "INSERT 0 0")
        db("recreate")
        self.assertEqual(query("SELECT 1;"), "1")
        self.assertEqual(query(counts), "739|2009-12-01|2011-12-09\n1\n1")

    def test_migration_repeat_recognizes_both_versions(self):
        result = db("migrate").stdout
        self.assertIn("Recognized 001_initial_schema", result)
        self.assertIn("Recognized 002_dq11_merchandise_metrics", result)
        self.assertNotIn("Applying", result)
        self.assertEqual(query("SELECT count(*) FROM retail_dw.dim_date;"), "739")

    def test_fixture_constraints_and_views(self):
        db("sql", "-q", sql=FIXTURE.read_text())
        self.assertEqual(query("SELECT count(*) FROM retail_dw.fact_sales;"), "0")
        self.assertEqual(query("SELECT count(*) FROM retail_control.replay_checkpoint;"), "0")

    def test_pb06_staging_sample(self):
        manifest_path = Path(os.environ["PB07_PB06_MANIFEST"])
        manifest = json.loads(manifest_path.read_text())
        self.assertEqual(manifest["rule_version"], "pb06-v1.2.0")
        self.assertTrue(manifest["reconciled"])
        self.assertEqual(manifest["source_partition"], "event_date=2009-12-01")
        insert_columns = [col for col in manifest["warehouse_staging_columns"] if col != "sales_amount"]
        columns = ",".join(insert_columns)
        catalog = query("""
            SELECT string_agg(column_name, ',' ORDER BY ordinal_position)
            FROM information_schema.columns
            WHERE table_schema='retail_stage' AND table_name='accepted_line' AND is_generated='NEVER';
        """)
        self.assertEqual(columns, catalog)
        entry = manifest["clean_files"][0]
        path = manifest_path.parent / "clean.parquet" / entry["path"]
        with path.open("rb") as stream:
            self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(), entry["sha256"])
        parquet = pq.ParquetFile(path)
        self.assertEqual(parquet.schema_arrow.field("unit_price").type, pa.decimal128(18, 4))
        self.assertEqual(parquet.schema_arrow.field("sales_amount").type, pa.decimal128(28, 4))
        rows = next(parquet.iter_batches(batch_size=6, columns=[*insert_columns, "sales_amount"])).to_pylist()
        self.assertEqual(len(rows), 6)
        expected = sorted((row["row_id"], row["sales_amount"]) for row in rows)
        payload = json.dumps([{key: str(value) if value is not None else None
                               for key, value in row.items() if key != "sales_amount"} for row in rows])
        # Psql COPY carries the JSON in one CSV field with a one-column temporary table.
        csv_input = io.StringIO()
        csv.writer(csv_input, lineterminator="\n").writerow([payload])
        snapshot = manifest["snapshot_id"]
        batch = manifest["batch_id"]
        attempt = manifest["attempt_id"]
        # Restrict manifest values interpolated as SQL literals to their fixed formats.
        self.assertRegex(snapshot, r"^[0-9a-f]{64}$")
        self.assertRegex(batch, r"^[0-9a-f]{64}$")
        self.assertEqual(str(UUID(attempt)), attempt)
        self.assertTrue(all(re.fullmatch(r"[a-z_]+", col) for col in insert_columns))
        results = query(rf"""
            BEGIN;
            CREATE TEMP TABLE sample (payload jsonb);
            COPY sample FROM STDIN WITH (FORMAT csv);
{csv_input.getvalue()}\.
            INSERT INTO retail_control.source_snapshot VALUES (
                '{snapshot}', 'fixture', 'fixture.xlsx', 1, now(), '2009-12-01', '2011-12-10', false);
            INSERT INTO retail_control.etl_batch (batch_id,snapshot_id,window_start,window_end)
            VALUES ('{batch}', '{snapshot}', '2009-12-01', '2009-12-02');
            INSERT INTO retail_control.etl_attempt (attempt_id,batch_id,rule_version,airflow_run_id,state)
            VALUES ('{attempt}', '{batch}', 'pb06-v1.2.0', 'fixture', 'RUNNING');
            INSERT INTO retail_stage.accepted_line ({columns})
            SELECT {columns} FROM sample
            CROSS JOIN LATERAL jsonb_populate_recordset(NULL::retail_stage.accepted_line, payload);
            SELECT row_id, sales_amount FROM retail_stage.accepted_line ORDER BY row_id;
            ROLLBACK;
        """)
        self.assertEqual(results.splitlines(), [f"{row_id}|{amount}" for row_id, amount in expected])
        self.assertEqual(query("SELECT count(*) FROM retail_stage.accepted_line;"), "0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
