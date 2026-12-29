from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from decimal import Decimal
import os
import unittest

import psycopg
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import money


class BrokenPool:
    @contextmanager
    def connection(self, **_kwargs):
        raise psycopg.OperationalError("deliberately unavailable fixture")
        yield  # pragma: no cover


class PB11ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(create_app())
        try:
            cls.client = cls.client_context.__enter__()
            cls.ready = cls.client.get("/api/v1/health/ready").status_code == 200
        except Exception as exc:
            cls.client_context.__exit__(None, None, None)
            raise unittest.SkipTest(f"PB11 PostgreSQL API integration unavailable: {type(exc).__name__}") from exc
        if not cls.ready:
            cls.client_context.__exit__(None, None, None)
            raise unittest.SkipTest("PB11 PostgreSQL API is not ready")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "client_context"):
            cls.client_context.__exit__(None, None, None)

    def test_liveness_and_readiness(self):
        self.assertEqual(self.client.get("/api/v1/health/live").json(), {"status": "ok"})
        response = self.client.get("/api/v1/health/ready")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ready", "database": "ready"})

    def test_overview_matches_verified_pb10_warehouse_results(self):
        response = self.client.get(
            "/api/v1/analytics/overview",
            params={"start_date": "2009-12-01", "end_date": "2009-12-04"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["metrics"]["eligible_transaction_lines"], 6500)
        self.assertEqual(body["metrics"]["gross_sales_gbp"], "117866.0100")
        self.assertEqual(body["metrics"]["cancellation_amount_gbp"], "1929.3900")
        self.assertEqual(body["metrics"]["net_sales_gbp"], "115936.6200")
        self.assertEqual(body["metrics"]["qualifying_orders"], 234)
        self.assertEqual(body["metrics"]["identified_customers"], 182)
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]), dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ) as connection:
            unknown_sale_lines = connection.execute(
                "SELECT COUNT(*) FROM retail_dw.v_active_transactions "
                "WHERE dq11_review_status='clear' AND record_status='sale' AND customer_key=0 "
                "AND full_date >= %s AND full_date < %s",
                (date(2009, 12, 1), date(2009, 12, 4)),
            ).fetchone()[0]
        self.assertEqual(body["metrics"]["unknown_customer_sale_lines"], unknown_sale_lines)
        self.assertEqual(body["source"]["latest_committed_event_date"], "2009-12-02")
        self.assertEqual(body["filters"]["start_date"], "2009-12-01")
        self.assertEqual([item["status"] for item in body["date_processing"]], ["processed", "processed", "not_processed"])

    def test_date_boundary_is_inclusive_start_exclusive_end(self):
        response = self.client.get(
            "/api/v1/analytics/overview",
            params={"start_date": "2009-12-02", "end_date": "2009-12-03"},
        )
        body = response.json()
        self.assertEqual(body["metrics"]["eligible_transaction_lines"], 3277)
        self.assertEqual(body["metrics"]["net_sales_gbp"], "62763.5900")
        self.assertEqual(len(body["date_processing"]), 1)

    def test_empty_and_unprocessed_date_is_zero_but_labeled(self):
        response = self.client.get(
            "/api/v1/analytics/overview",
            params={"start_date": "2009-12-03", "end_date": "2009-12-04"},
        )
        body = response.json()
        self.assertEqual(body["metrics"]["eligible_transaction_lines"], 0)
        self.assertEqual(body["metrics"]["net_sales_gbp"], "0.0000")
        self.assertEqual(body["date_processing"][0]["status"], "not_processed")
        self.assertIsNone(body["date_processing"][0]["net_sales_gbp"])

    def test_product_and_country_filters_match_pb10_contract(self):
        product = self.client.get(
            "/api/v1/analytics/overview",
            params=[("start_date", "2009-12-01"), ("end_date", "2009-12-03"), ("stock_code", "85123A")],
        ).json()
        self.assertEqual(product["filters"]["stock_codes"], ["85123A"])
        self.assertGreater(product["metrics"]["eligible_transaction_lines"], 0)

        country = self.client.get(
            "/api/v1/analytics/overview",
            params=[("start_date", "2009-12-01"), ("end_date", "2009-12-03"), ("country", "United Kingdom")],
        ).json()
        self.assertEqual(country["filters"]["country_names"], ["United Kingdom"])
        self.assertLess(country["metrics"]["eligible_transaction_lines"], 6500)

    def test_invalid_request_params_use_consistent_422_error(self):
        for params in (
            {"start_date": "2009-12-01"},
            {"start_date": "2009-12-03", "end_date": "2009-12-03"},
            {"start_date": "not-a-date", "end_date": "2009-12-03"},
            {"start_date": "2009-12-01", "end_date": "2009-12-03", "stock_code": ""},
        ):
            response = self.client.get("/api/v1/analytics/overview", params=params)
            self.assertEqual(response.status_code, 422)
            expected_code = "invalid_filter" if "stock_code" in params else "invalid_request" if "not-a-date" in str(params) else "invalid_date_range"
            self.assertEqual(response.json()["error"]["code"], expected_code)

    def test_filter_values_are_parameterized_against_injection_strings(self):
        response = self.client.get(
            "/api/v1/analytics/overview",
            params=[("start_date", "2009-12-01"), ("end_date", "2009-12-03"), ("stock_code", "' OR TRUE --")],
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["metrics"]["eligible_transaction_lines"], 0)

    def test_unknown_customer_exclusion_is_disclosed_without_customer_ids(self):
        response = self.client.get(
            "/api/v1/analytics/overview",
            params={"start_date": "2009-12-01", "end_date": "2009-12-03"},
        )
        body = response.json()
        self.assertIn("unknown_customer_sale_lines", body["metrics"])
        self.assertNotIn("customer_id", str(body).lower())
        self.assertNotIn("customer_key", str(body).lower())

    def test_response_schema_and_openapi_are_documented(self):
        self.assertEqual(self.client.get("/docs").status_code, 200)
        schema = self.client.get("/openapi.json").json()
        self.assertIn("/api/v1/analytics/overview", schema["paths"])
        self.assertIn("/api/v1/health/ready", schema["paths"])
        self.assertEqual(schema["info"]["title"], "RetailInsight Analytics API")

    def test_api_role_is_read_only_and_cannot_write_warehouse_tables(self):
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]), dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ) as connection:
            readonly = connection.execute("SHOW default_transaction_read_only").fetchone()[0]
            can_insert_fact = connection.execute(
                "SELECT has_table_privilege(current_user, 'retail_dw.fact_sales', 'INSERT')"
            ).fetchone()[0]
            can_update_control = connection.execute(
                "SELECT has_table_privilege(current_user, 'retail_control.etl_batch', 'UPDATE')"
            ).fetchone()[0]
        self.assertEqual(readonly, "on")
        self.assertFalse(can_insert_fact)
        self.assertFalse(can_update_control)

    def test_database_connection_failure_returns_sanitized_503(self):
        client = TestClient(create_app(pool_override=BrokenPool()))
        with client:
            response = client.get("/api/v1/health/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {
            "error": {"code": "database_unavailable", "message": "Analytical data is temporarily unavailable."}
        })
        self.assertNotIn("deliberately unavailable", response.text)

    def test_decimal_serialization_is_exact(self):
        self.assertEqual(money(Decimal("1.2")), "1.2000")
        self.assertEqual(money(Decimal("-1929.39")), "-1929.3900")


if __name__ == "__main__":
    unittest.main()
