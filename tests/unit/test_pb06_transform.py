"""Small fixture-driven PySpark checks for PB06 rules."""

from datetime import date, datetime
from decimal import Decimal
import unittest

from pyspark.sql import SparkSession, types as T

from pipeline.transform.pb06_transform import (
    batch_identity,
    invalid_date_batch_identity,
    transform,
    verify_snapshot_partition_reconciliation,
)

SNAPSHOT = "a" * 64
SCHEMA = T.StructType([
    T.StructField("row_id", T.StringType(), False),
    T.StructField("snapshot_id", T.StringType(), False),
    T.StructField("source_sheet", T.StringType(), False),
    T.StructField("source_row_number", T.LongType(), False),
    T.StructField("invoice_no", T.StringType()),
    T.StructField("stock_code", T.StringType()),
    T.StructField("description", T.StringType()),
    T.StructField("quantity", T.LongType()),
    T.StructField("invoice_date", T.TimestampType()),
    T.StructField("unit_price", T.DecimalType(18, 4)),
    T.StructField("customer_id", T.StringType()),
    T.StructField("country", T.StringType()),
    T.StructField("source_values_json", T.StringType(), False),
    T.StructField("event_date", T.DateType()),
])


def fixture_row(n, *, invoice="I100", code="10001", qty=2, price="3.2500", customer="123",
                invoice_date=datetime(2009, 12, 1, 9)):
    return (
        f"{n:064x}", SNAPSHOT, "Year 2009-2010", n, invoice, code, "Widget", qty,
        invoice_date, Decimal(price) if price is not None else None,
        customer, "United Kingdom", "{}", datetime(2009, 12, 1).date(),
    )


class PB06TransformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder.master("local[2]").appName("PB06-fixture-tests")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.sql.session.timeZone", "UTC")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def frame(self, rows):
        return self.spark.createDataFrame(rows, SCHEMA)

    def test_sales_cancellations_and_missing_customer(self):
        rows = [
            fixture_row(1),
            fixture_row(2, invoice="C200", qty=-1),
            fixture_row(3, invoice="I101", customer=None),
        ]
        accepted, rejected = transform(self.frame(rows), "b" * 64, "attempt", SNAPSHOT)
        collected = accepted.collect()
        got = {r.invoice_no: r for r in collected}
        self.assertEqual(3, accepted.count())
        self.assertEqual(0, rejected.count())
        sale = next(r for r in collected if r.source_row_number == 1)
        self.assertEqual("sale", sale.record_status)
        self.assertEqual(Decimal("6.5000"), sale.sales_amount)
        self.assertEqual("cancellation", got["C200"].record_status)
        self.assertTrue(got["C200"].is_cancellation)
        missing_customer = next(r for r in collected if r.source_row_number == 3)
        self.assertIsNone(missing_customer.customer_id)

    def test_invalid_quantity_and_price_quarantine(self):
        rows = [fixture_row(4, qty=None), fixture_row(5, price=None)]
        accepted, rejected = transform(self.frame(rows), "b" * 64, "attempt", SNAPSHOT)
        self.assertEqual(0, accepted.count())
        self.assertEqual(2, rejected.count())
        self.assertEqual({"DQ03_INVALID_NUMERIC"}, {r.dq_reason for r in rejected.collect()})

    def test_adjustment_and_zero_price_are_retained_with_flags(self):
        rows = [fixture_row(6, qty=-2), fixture_row(7, price="0.0000")]
        accepted, rejected = transform(self.frame(rows), "b" * 64, "attempt", SNAPSHOT)
        got = {r.source_row_number: r for r in accepted.collect()}
        self.assertEqual(0, rejected.count())
        self.assertEqual("adjustment", got[6].record_status)
        self.assertIn("DQ07_ADJUSTMENT_REVIEW", got[6].dq_reason)
        self.assertEqual("free_zero", got[7].record_status)
        self.assertIn("DQ08_FREE_ZERO_REVIEW", got[7].dq_reason)

    def test_duplicate_business_candidates_are_retained(self):
        rows = [fixture_row(8), fixture_row(9)]
        accepted, rejected = transform(self.frame(rows), "b" * 64, "attempt", SNAPSHOT)
        got = accepted.collect()
        self.assertEqual(2, len(got))
        self.assertTrue(all("DQ09_POTENTIAL_DUPLICATE" in r.dq_reason for r in got))
        self.assertEqual(0, rejected.count())

    def test_conflicting_cancellation_sign_is_quarantined(self):
        accepted, rejected = transform(
            self.frame([fixture_row(10, invoice="C300", qty=1)]), "b" * 64, "attempt", SNAPSHOT
        )
        self.assertEqual(0, accepted.count())
        self.assertIn("DQ06_DQ07_CANCELLATION_SIGN_CONFLICT", rejected.first().dq_reason)

    def test_required_identifier_and_invalid_timestamp_are_quarantined(self):
        rows = [fixture_row(11, invoice=""), fixture_row(12, invoice_date=None)]
        accepted, rejected = transform(self.frame(rows), "b" * 64, "attempt", SNAPSHOT)
        self.assertEqual(0, accepted.count())
        self.assertEqual(2, rejected.count())
        self.assertEqual(
            {"DQ01_REQUIRED_IDENTIFIER", "DQ02_INVALID_TIMESTAMP"},
            {r.dq_reason for r in rejected.collect()},
        )

    def test_dq11_accepts_alphanumeric_codes_without_modifying_values(self):
        codes = ["85123A", "A123", "POST"]
        accepted, rejected = transform(
            self.frame([fixture_row(n, code=code) for n, code in enumerate(codes, 13)]),
            "b" * 64, "attempt", SNAPSHOT,
        )
        rows = accepted.collect()
        self.assertEqual(set(codes), {row.stock_code for row in rows})
        self.assertTrue(all(row.record_status == "sale" and row.dq_reason == "" for row in rows))
        self.assertEqual(0, rejected.count())

    def test_dq11_flags_ambiguous_codes_and_leaves_disposition_to_validation(self):
        accepted, rejected = transform(
            self.frame([
                fixture_row(16, code="BANK CHARGES"),
                fixture_row(17, code="gift_0001_10", qty=None),
            ]), "b" * 64, "attempt", SNAPSHOT,
        )
        sale, = accepted.collect()
        invalid, = rejected.collect()
        self.assertEqual("BANK CHARGES", sale.stock_code)
        self.assertEqual("sale", sale.record_status)
        self.assertEqual("DQ11_PRODUCT_CODE_REVIEW", sale.dq_reason)
        self.assertEqual("gift_0001_10", invalid.stock_code)
        self.assertEqual(
            {"DQ03_INVALID_NUMERIC", "DQ11_PRODUCT_CODE_REVIEW"}, set(invalid.dq_reason.split(","))
        )

    def test_dq12_snapshot_partition_reconciliation_and_invalid_date_identity(self):
        manifest = {
            "source_row_count": 8,
            "dated_partitions": {"2009-12-01": 7},
            "invalid_date_row_count": 1,
        }
        counts = verify_snapshot_partition_reconciliation(manifest)
        self.assertEqual(8, counts["partitioned_row_count"])
        self.assertEqual(1, counts["invalid_date_row_count"])
        self.assertEqual(invalid_date_batch_identity(SNAPSHOT), invalid_date_batch_identity(SNAPSHOT))
        manifest["source_row_count"] = 9
        with self.assertRaisesRegex(ValueError, "DQ12"):
            verify_snapshot_partition_reconciliation(manifest)

    def test_empty_batch_and_deterministic_batch_identity(self):
        empty = self.frame([])
        accepted, rejected = transform(empty, "b" * 64, "attempt", SNAPSHOT)
        self.assertEqual(0, accepted.count())
        self.assertEqual(0, rejected.count())
        self.assertEqual(batch_identity(SNAPSHOT, date(2009, 12, 1)),
                         batch_identity(SNAPSHOT, date(2009, 12, 1)))


if __name__ == "__main__":
    unittest.main()
