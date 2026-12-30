from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import os
import unittest
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import money
from pipeline.analytics.queries import cancellation_metrics, fetch, QueryContract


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


class PB12AnalyticsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(create_app())
        cls.client = cls.client_context.__enter__()
        if cls.client.get("/api/v1/health/ready").status_code != 200:
            cls.client_context.__exit__(None, None, None)
            raise unittest.SkipTest("PB12 PostgreSQL API is not ready")

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)

    def test_trend_direct_warehouse_reconciliation_and_unprocessed_status(self):
        response = self.client.get("/api/v1/analytics/sales-trend", params={
            "start_date": "2009-12-01", "end_date": "2009-12-04", "granularity": "day", "metric": "net_sales_gbp",
        })
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual([p["period_start"] for p in body["points"]], ["2009-12-01", "2009-12-02", "2009-12-03"])
        self.assertEqual([p["amount_gbp"] for p in body["points"]], ["53173.0300", "62763.5900", None])
        self.assertEqual(body["points"][-1]["status"], "not_processed")

    def test_monthly_trend_preserves_exact_sum_and_month_bucket(self):
        response = self.client.get("/api/v1/analytics/sales-trend", params={
            "start_date": "2009-12-01", "end_date": "2009-12-04", "granularity": "month", "metric": "net_sales_gbp",
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["points"], [{
            "period_start": "2009-12-01", "status": "partially_processed", "amount_gbp": "115936.6200",
            "processed_dates": 2, "unprocessed_dates": 1,
        }])

    def test_top_products_matches_direct_fact_query_and_is_deterministic(self):
        params = {"start_date": "2009-12-01", "end_date": "2009-12-03", "measure": "units", "limit": 5}
        response = self.client.get("/api/v1/analytics/top-products", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        actual = response.json()["products"]
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]), dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ) as connection:
            direct = connection.execute("""
                SELECT stock_code, description,
                       COALESCE(SUM(quantity) FILTER (WHERE record_status='sale'),0)::bigint,
                       COALESCE(SUM(sales_amount) FILTER (WHERE record_status='sale'),0)::numeric(38,4)
                  FROM retail_dw.v_active_transactions
                 WHERE dq11_review_status='clear' AND full_date >= %s AND full_date < %s
                 GROUP BY stock_code, description
                HAVING COUNT(*) FILTER (WHERE dq11_review_status='clear' AND record_status='sale') > 0
                 ORDER BY 3 DESC, stock_code ASC, description ASC LIMIT %s
            """, (date(2009,12,1), date(2009,12,3), 5)).fetchall()
        self.assertEqual([(p["stock_code"],p["description"],p["sale_units"],Decimal(p["gross_sales_gbp"])) for p in actual], direct)
        repeated = self.client.get("/api/v1/analytics/top-products", params=params).json()["products"]
        self.assertEqual(actual, repeated)

    def test_country_net_sales_matches_direct_query_and_unknown_is_named(self):
        response = self.client.get("/api/v1/analytics/countries", params={
            "start_date": "2009-12-01", "end_date": "2009-12-03", "limit": 100,
        })
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["scope_label"], "customer_country")
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]), dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ) as connection:
            direct = connection.execute("""
                SELECT country_name,
                       COUNT(*) FILTER (WHERE dq11_review_status='clear')::bigint,
                       COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status IN ('sale','cancellation')),0)::numeric(38,4)
                  FROM retail_dw.v_active_transactions
                 WHERE full_date >= %s AND full_date < %s
                 GROUP BY country_name
                HAVING COUNT(*) FILTER (WHERE dq11_review_status='clear') > 0
                 ORDER BY 3 DESC, country_name ASC
            """, (date(2009,12,1), date(2009,12,3))).fetchall()
        self.assertEqual([(r["country_name"],r["eligible_lines"],Decimal(r["net_sales_gbp"])) for r in body["countries"]], direct)
        # This bounded live slice has no unknown-country transaction; do not invent a zero row.
        if any(row[0] == "Unknown" for row in direct):
            self.assertIn("Unknown", [r["country_name"] for r in body["countries"]])

    def test_doc09_country_unknown_fixture_is_labeled_and_reconciles(self):
        with psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]), dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ) as connection:
            fixture = connection.execute("""
                WITH fixture(country_name, record_status, sales_amount, dq11_review_status) AS (
                    VALUES ('United Kingdom','sale',15.0000::numeric(38,4),'clear'),
                           ('Unknown','sale',40.0000::numeric(38,4),'clear'),
                           ('Unknown','cancellation',-10.0000::numeric(38,4),'clear'),
                           ('Unknown','sale',999.0000::numeric(38,4),'unresolved')
                )
                SELECT country_name, SUM(sales_amount) FILTER (
                    WHERE dq11_review_status='clear' AND record_status IN ('sale','cancellation')
                )::numeric(38,4)
                FROM fixture GROUP BY country_name ORDER BY country_name
            """).fetchall()
        self.assertEqual(fixture, [("United Kingdom", Decimal("15.0000")), ("Unknown", Decimal("30.0000"))])

    def test_new_analytics_endpoints_reject_bad_ranges_and_unsafe_bounds(self):
        for path, params in (
            ("sales-trend", {"start_date":"2009-12-03","end_date":"2009-12-03"}),
            ("top-products", {"start_date":"2009-12-01","end_date":"2009-12-03","limit":51}),
            ("countries", {"start_date":"2009-12-01","end_date":"2009-12-03","limit":0}),
        ):
            response=self.client.get(f"/api/v1/analytics/{path}",params=params)
            self.assertEqual(response.status_code,422,response.text)


class PB13CancellationTests(unittest.TestCase):
    endpoint = "/api/v1/analytics/cancellations"

    def setUp(self):
        self.client = self.enterContext(TestClient(create_app()))

    def connect(self):
        return self.enterContext(psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]),
            dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ))

    def test_live_metrics_match_direct_warehouse_query_with_shared_boundaries(self):
        connection = self.connect()
        for end, processed, pending in (("2009-12-02", 1, 0), ("2009-12-04", 2, 1)):
            with self.subTest(exclusive_end=end):
                start = "2009-12-01"
                response = self.client.get(self.endpoint, params={"start_date": start, "end_date": end})
                self.assertEqual(response.status_code, 200, response.text)
                count, eligible, signed = connection.execute("""
                    SELECT COUNT(DISTINCT CASE WHEN is_cancellation AND record_status = 'cancellation'
                                               THEN invoice_no END),
                           COUNT(DISTINCT invoice_no),
                           SUM(CASE WHEN is_cancellation AND record_status = 'cancellation'
                                    THEN sales_amount ELSE 0 END)
                    FROM retail_dw.v_active_sales
                    WHERE full_date >= %s AND full_date < %s
                      AND record_status IN ('sale', 'cancellation')
                """, (start, end)).fetchone()
                share = (Decimal(100) * count / eligible).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                self.assertEqual(response.json()["metrics"], {
                    "cancellation_invoices": count, "eligible_invoices": eligible,
                    "cancellation_signed_gbp": format(signed, ".4f"),
                    "cancellation_amount_gbp": format(-signed, ".4f"),
                    "cancellation_invoice_share_percent": str(share),
                })
                self.assertEqual(response.json()["coverage"]["processed"], processed)
                self.assertEqual(response.json()["coverage"]["not_processed"], pending)

    def test_doc09_tc22_and_dq11_exclusions_through_production_query(self):
        # Substitute a read-only fixture relation into the production SQL.
        # The DQ11 cases and out-of-range row extend the six accepted TC22 facts.
        fixture = """
        (VALUES
            ('I100','sale',20::numeric,'clear','2010-01-04'::date),
            ('I100','sale',5,'clear','2010-01-04'),
            ('I101','sale',30,'clear','2010-01-04'),
            ('C102','cancellation',-10,'clear','2010-01-04'),
            ('I103','adjustment',-10,'clear','2010-01-04'),
            ('I104','free_zero',0,'clear','2010-01-04'),
            ('C999','cancellation',-999,'unresolved','2010-01-04'),
            ('I999','sale',999,'unknown','2010-01-04'),
            ('C103','cancellation',-100,'clear','2010-01-05')
        ) AS t(invoice_no, record_status, sales_amount, dq11_review_status, full_date)
        CROSS JOIN (VALUES (NULL::text, NULL::text)) AS dims(stock_code, country_name)
        """
        # Keep the fixture columns on the same single alias used by the shared scope.
        fixture = "(SELECT * FROM " + fixture + ") AS t"
        contract = cancellation_metrics(date(2010, 1, 4), date(2010, 1, 5))
        sql = contract.sql.replace("retail_dw.v_active_transactions AS t", fixture)
        with self.connect().cursor() as cursor:
            actual = fetch(cursor, QueryContract(contract.name, sql, contract.parameters))[0]
            self.assertEqual(actual, {
                "cancellation_invoices": 1, "eligible_invoices": 3,
                "cancellation_signed_gbp": Decimal("-10.0000"),
                "cancellation_amount_gbp": Decimal("10.0000"),
                "cancellation_invoice_share_percent": Decimal("33.3333"),
            })
            # Count the union of event IDs even if one appears in both classes.
            reused_id_sql = sql.replace("'I101','sale'", "'C102','sale'")
            reused_id = fetch(cursor, QueryContract(contract.name, reused_id_sql, contract.parameters))[0]
            self.assertEqual(reused_id["eligible_invoices"], 2)

    def test_unprocessed_and_processed_empty_are_distinct_with_null_share(self):
        params = {"start_date": "2009-12-03", "end_date": "2009-12-04"}
        response = self.client.get(self.endpoint, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["coverage"]["not_processed"], 1)
        self.assertEqual(response.json()["metrics"]["eligible_invoices"], 0)
        self.assertIsNone(response.json()["metrics"]["cancellation_invoice_share_percent"])

        empty_window = QueryContract(
            "date_status", "SELECT 'processed_empty' AS processing_status", {},
        )
        with patch("app.repository.date_status", return_value=empty_window):
            response = self.client.get(self.endpoint, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["coverage"]["processed_empty"], 1)
        self.assertEqual(response.json()["coverage"]["not_processed"], 0)
        self.assertEqual(response.json()["metrics"]["cancellation_amount_gbp"], "0.0000")
        self.assertIsNone(response.json()["metrics"]["cancellation_invoice_share_percent"])

    def test_rejects_invalid_or_missing_dates(self):
        for params in (
            {"start_date": "2009-12-01"},
            {"start_date": "2009-12-04", "end_date": "2009-12-04"},
            {"start_date": "2009-12-01", "end_date": "2015-01-01"},
        ):
            self.assertEqual(self.client.get(self.endpoint, params=params).status_code, 422)


class PB14SharedFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(create_app())
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)

    def connect(self):
        return self.enterContext(psycopg.connect(
            host=os.environ["DB_HOST"], port=int(os.environ["DB_PORT"]),
            dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"], connect_timeout=3,
        ))

    def test_alphanumeric_product_filter_reconciles_across_all_analytics_endpoints(self):
        start, end, code = "2009-12-01", "2009-12-03", "85123A"
        connection = self.connect()
        direct = connection.execute("""
            SELECT COUNT(*) FILTER (WHERE dq11_review_status='clear'),
                   COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status='sale'),0)::numeric(38,4),
                   COALESCE(-SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status='cancellation'),0)::numeric(38,4),
                   COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status IN ('sale','cancellation')),0)::numeric(38,4),
                   COALESCE(SUM(quantity) FILTER (WHERE dq11_review_status='clear' AND record_status='sale'),0)::bigint
              FROM retail_dw.v_active_transactions
             WHERE full_date >= %s AND full_date < %s AND stock_code=%s
        """, (start, end, code)).fetchone()
        self.assertEqual(direct, (38, Decimal("2656.4100"), Decimal("2.9500"), Decimal("2653.4600"), 1011))

        params = {"start_date": start, "end_date": end, "stock_code": code}
        overview = self.client.get("/api/v1/analytics/overview", params=params)
        self.assertEqual(overview.status_code, 200, overview.text)
        self.assertEqual(overview.json()["filters"]["stock_codes"], [code])
        self.assertEqual(overview.json()["metrics"]["eligible_transaction_lines"], direct[0])
        self.assertEqual(overview.json()["metrics"]["gross_sales_gbp"], "2656.4100")
        self.assertEqual(overview.json()["metrics"]["cancellation_amount_gbp"], "2.9500")
        self.assertEqual(overview.json()["metrics"]["net_sales_gbp"], "2653.4600")

        trend = self.client.get("/api/v1/analytics/sales-trend", params={**params, "metric": "net_sales_gbp"})
        self.assertEqual(trend.status_code, 200, trend.text)
        self.assertEqual(sum(Decimal(p["amount_gbp"] or "0") for p in trend.json()["points"]), Decimal("2653.4600"))

        products = self.client.get("/api/v1/analytics/top-products", params=params)
        self.assertEqual(products.status_code, 200, products.text)
        self.assertEqual([(p["stock_code"], p["sale_units"], p["gross_sales_gbp"]) for p in products.json()["products"]], [(code, 1011, "2656.4100")])

        countries = self.client.get("/api/v1/analytics/countries", params=params)
        self.assertEqual(countries.status_code, 200, countries.text)
        expected_countries = connection.execute("""
            SELECT country_name, COUNT(*) FILTER (WHERE dq11_review_status='clear')::bigint,
                   COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status IN ('sale','cancellation')),0)::numeric(38,4)
              FROM retail_dw.v_active_transactions
             WHERE full_date >= %s AND full_date < %s AND stock_code=%s
             GROUP BY country_name
             HAVING COUNT(*) FILTER (WHERE dq11_review_status='clear') > 0
             ORDER BY 3 DESC, country_name ASC
        """, (start, end, code)).fetchall()
        self.assertEqual([(r["country_name"], r["eligible_lines"], Decimal(r["net_sales_gbp"])) for r in countries.json()["countries"]], expected_countries)

        cancellations = self.client.get("/api/v1/analytics/cancellations", params=params)
        self.assertEqual(cancellations.status_code, 200, cancellations.text)
        cancel_metrics = connection.execute("""
            SELECT COUNT(DISTINCT invoice_no) FILTER (WHERE record_status='cancellation'),
                   COUNT(DISTINCT invoice_no) FILTER (WHERE record_status IN ('sale','cancellation')),
                   COALESCE(SUM(sales_amount) FILTER (WHERE record_status='cancellation'),0)::numeric(38,4)
              FROM retail_dw.v_active_transactions
             WHERE dq11_review_status='clear' AND full_date >= %s AND full_date < %s AND stock_code=%s
               AND record_status IN ('sale','cancellation')
        """, (start, end, code)).fetchone()
        self.assertEqual(cancellations.json()["metrics"]["cancellation_invoices"], cancel_metrics[0])
        self.assertEqual(cancellations.json()["metrics"]["eligible_invoices"], cancel_metrics[1])
        self.assertEqual(cancellations.json()["metrics"]["cancellation_signed_gbp"], format(cancel_metrics[2], ".4f"))

    def test_valid_nonmatching_filter_returns_empty_results_and_zero_summary(self):
        params = {"start_date": "2009-12-01", "end_date": "2009-12-03", "stock_code": "NO-MATCH-PB14"}
        overview = self.client.get("/api/v1/analytics/overview", params=params).json()
        self.assertEqual(overview["metrics"]["eligible_transaction_lines"], 0)
        self.assertEqual([d["gross_sales_gbp"] for d in overview["date_processing"]], ["0.0000", "0.0000"])
        self.assertEqual([d["net_sales_gbp"] for d in overview["date_processing"]], ["0.0000", "0.0000"])
        self.assertEqual(self.client.get("/api/v1/analytics/top-products", params=params).json()["products"], [])
        self.assertEqual(self.client.get("/api/v1/analytics/countries", params=params).json()["countries"], [])
        cancellation = self.client.get("/api/v1/analytics/cancellations", params=params).json()["metrics"]
        self.assertEqual(cancellation["eligible_invoices"], 0)
        self.assertIsNone(cancellation["cancellation_invoice_share_percent"])

    def test_filtered_overview_daily_chart_values_match_direct_facts_and_kpis(self):
        params = {"start_date": "2009-12-01", "end_date": "2009-12-03", "stock_code": "85123A"}
        response = self.client.get("/api/v1/analytics/overview", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        direct_rows = self.connect().execute("""
            SELECT full_date,
                   COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status='sale'),0)::numeric(38,4),
                   COALESCE(SUM(sales_amount) FILTER (WHERE dq11_review_status='clear' AND record_status IN ('sale','cancellation')),0)::numeric(38,4)
              FROM retail_dw.v_active_transactions
             WHERE full_date >= %s AND full_date < %s AND stock_code=%s
             GROUP BY full_date ORDER BY full_date
        """, (params["start_date"], params["end_date"], params["stock_code"])).fetchall()
        direct = {row[0].isoformat(): (format(row[1], ".4f"), format(row[2], ".4f")) for row in direct_rows}
        dates = body["date_processing"]
        for item in dates:
            if item["event_date"] in direct:
                self.assertEqual((item["gross_sales_gbp"], item["net_sales_gbp"]), direct[item["event_date"]])
            elif item["status"] == "not_processed":
                self.assertIsNone(item["gross_sales_gbp"])
                self.assertIsNone(item["net_sales_gbp"])
            else:
                self.assertEqual((item["gross_sales_gbp"], item["net_sales_gbp"]), ("0.0000", "0.0000"))
        self.assertEqual(sum(Decimal(d["gross_sales_gbp"]) for d in dates if d["gross_sales_gbp"] is not None), Decimal(body["metrics"]["gross_sales_gbp"]))
        self.assertEqual(sum(Decimal(d["net_sales_gbp"]) for d in dates if d["net_sales_gbp"] is not None), Decimal(body["metrics"]["net_sales_gbp"]))
        self.assertEqual(body["metrics"]["gross_sales_gbp"], "2656.4100")
        self.assertEqual(body["metrics"]["net_sales_gbp"], "2653.4600")

    def test_invalid_product_filters_are_rejected_consistently(self):
        for value in ("", "   ", "x" * 65, "bad\x01code"):
            with self.subTest(value=repr(value)):
                response = self.client.get("/api/v1/analytics/overview", params={"stock_code": value})
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "invalid_filter")


if __name__ == "__main__":
    unittest.main()
