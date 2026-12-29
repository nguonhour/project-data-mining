from datetime import date
import unittest

from pipeline.analytics.queries import by_dimension, date_status, fetch, summary


class FakeCursor:
    description = [(name,) for name in ("eligible_lines", "signed_amount_gbp")]

    def __init__(self):
        self.operation = None
        self.parameters = None

    def execute(self, operation, parameters):
        self.operation = operation
        self.parameters = parameters

    def fetchall(self):
        return [(2, "12.5000")]


class PB10QueryContractTests(unittest.TestCase):
    def test_half_open_date_and_dimension_filters_are_bound_parameters(self):
        contract = summary(
            date(2009, 12, 1),
            date(2009, 12, 3),
            stock_codes=["85123A"],
            country_names=["United Kingdom"],
        )
        self.assertIn("t.full_date >= %(start_date)s::date", contract.sql)
        self.assertIn("t.full_date < %(end_date_exclusive)s::date", contract.sql)
        self.assertIn("t.stock_code = ANY(%(stock_codes)s::text[])", contract.sql)
        self.assertEqual(contract.parameters["stock_codes"], ["85123A"])
        self.assertEqual(contract.parameters["country_names"], ["United Kingdom"])

    def test_incomplete_or_reversed_date_ranges_are_rejected(self):
        with self.assertRaises(ValueError):
            summary(date(2009, 12, 1))
        with self.assertRaises(ValueError):
            summary(date(2009, 12, 3), date(2009, 12, 3))
        with self.assertRaises(ValueError):
            date_status(date(2009, 12, 4), date(2009, 12, 3))

    def test_grouping_only_accepts_supported_dimensions(self):
        for dimension in ("date", "product", "country"):
            contract = by_dimension(dimension)
            self.assertEqual(contract.name, f"by_{dimension}")
            if dimension == "date":
                self.assertNotIn("HAVING", contract.sql)
            else:
                self.assertIn("HAVING COUNT(*) FILTER (WHERE dq11_review_status = 'clear') > 0", contract.sql)
        with self.assertRaises(ValueError):
            by_dimension("customer_id")

    def test_unresolved_and_unknown_dq11_rows_are_visible_but_not_eligible(self):
        contract = summary()
        self.assertIn("dq11_review_status = 'unresolved'", contract.sql)
        self.assertIn("dq11_review_status = 'unknown'", contract.sql)
        self.assertIn("dq11_review_status = 'clear'", contract.sql)
        self.assertIn("retail_dw.v_active_transactions", contract.sql)

    def test_fetch_preserves_named_columns_and_executes_bound_parameters(self):
        cursor = FakeCursor()
        rows = fetch(cursor, summary(date(2009, 12, 1), date(2009, 12, 2)))
        self.assertEqual(rows, [{"eligible_lines": 2, "signed_amount_gbp": "12.5000"}])
        self.assertEqual(cursor.parameters["start_date"], date(2009, 12, 1))
        self.assertEqual(cursor.parameters["end_date_exclusive"], date(2009, 12, 2))

    def test_date_status_has_separate_processed_empty_and_unprocessed_states(self):
        contract = date_status(date(2009, 12, 1), date(2009, 12, 4))
        for status in ("processed", "processed_empty", "processed_no_accepted", "not_processed", "outside_source"):
            self.assertIn(f"'{status}'", contract.sql)


if __name__ == "__main__":
    unittest.main()
