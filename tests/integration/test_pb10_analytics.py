"""Read-only PB10 contract checks against the existing PB08 warehouse."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import os
from pathlib import Path
import re
import subprocess
import unittest

from pipeline.analytics.queries import by_dimension, daily_sales_amounts, date_status, summary


ROOT = Path(__file__).resolve().parents[2]
CONTAINER = os.environ.get("PB10_POSTGRES_CONTAINER", "retailinsight-pb08-db-1")
PARAMETER = re.compile(r"%\(([a-z_]+)\)s")


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, date):
        return "'" + value.isoformat() + "'"
    if isinstance(value, list):
        return "ARRAY[" + ",".join(_literal(item) for item in value) + "]"
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    raise TypeError(type(value).__name__)


def _render(contract):
    return PARAMETER.sub(lambda match: _literal(contract.parameters[match.group(1)]), contract.sql)


def _psql(sql):
    command = [
        "docker", "exec", "-i", CONTAINER, "sh", "-ec",
        'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -w -qAt -F "|" -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
    ]
    result = subprocess.run(command, input=sql, text=True, capture_output=True, check=True, cwd=ROOT)
    return [line for line in result.stdout.splitlines() if line]


class PB10ExistingWarehouseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            subprocess.run(["docker", "inspect", "--type=container", CONTAINER], check=True, capture_output=True)
        except (FileNotFoundError, subprocess.CalledProcessError) as exc:
            raise unittest.SkipTest(f"existing warehouse container unavailable: {exc}") from exc

    def test_summary_matches_daily_view_and_direct_aggregation(self):
        contract = summary(date(2009, 12, 1), date(2009, 12, 3))
        result = _psql(
            "WITH contract AS (" + _render(contract) + ")\n"
            "SELECT eligible_lines,dq11_review_lines,dq11_unknown_lines,signed_amount_gbp,"
            "gross_sales_gbp,cancellation_amount_gbp,net_sales_gbp,qualifying_orders,"
            "identified_customers,cancellation_invoices FROM contract;\n"
        )[0].split("|")
        self.assertEqual(result[:3], ["6500", "0", "0"])
        self.assertEqual(result[3:7], ["115936.6200", "117866.0100", "1929.3900", "115936.6200"])

        direct = _psql(
            "SELECT COUNT(*),SUM(sales_amount),"
            "SUM(sales_amount) FILTER (WHERE record_status='sale'),"
            "-SUM(sales_amount) FILTER (WHERE record_status='cancellation'),"
            "SUM(sales_amount) FILTER (WHERE record_status IN ('sale','cancellation')) "
            "FROM retail_dw.v_active_sales WHERE full_date >= '2009-12-01' AND full_date < '2009-12-03';\n"
        )[0].split("|")
        self.assertEqual(result[0], direct[0])
        self.assertEqual(result[3:7], direct[1:5])
        direct_distinct = _psql(
            "SELECT COUNT(DISTINCT invoice_no) FILTER (WHERE record_status='sale'),"
            "COUNT(DISTINCT customer_key) FILTER (WHERE record_status='sale' AND customer_key<>0),"
            "COUNT(DISTINCT invoice_no) FILTER (WHERE record_status='cancellation') "
            "FROM retail_dw.v_active_sales WHERE full_date >= '2009-12-01' AND full_date < '2009-12-03';\n"
        )[0].split("|")
        self.assertEqual(result[7:10], direct_distinct)

        by_date_rows = _psql(_render(by_dimension("date", date(2009, 12, 1), date(2009, 12, 3))) + ";\n")
        self.assertEqual(len(by_date_rows), 2)
        self.assertEqual(by_date_rows[0].split("|")[0], "2009-12-01")
        self.assertEqual(by_date_rows[1].split("|")[0], "2009-12-02")
        self.assertEqual(
            sum((Decimal(row.split("|")[3]) for row in by_date_rows), Decimal("0")),
            Decimal("115936.6200"),
        )

    def test_product_and_country_groups_reconcile_to_the_same_scope(self):
        expected = Decimal("115936.6200")
        for dimension in ("product", "country"):
            rows = _psql(_render(by_dimension(dimension, date(2009, 12, 1), date(2009, 12, 3))) + ";\n")
            amount_column = 4 if dimension == "product" else 3
            self.assertTrue(rows, dimension)
            self.assertEqual(
                sum((Decimal(row.split("|")[amount_column]) for row in rows), Decimal("0")), expected
            )

    def test_processed_dates_and_not_yet_processed_date_are_distinguished(self):
        rows = _psql(_render(date_status(date(2009, 12, 1), date(2009, 12, 4))) + ";\n")
        status = {row.split("|")[0]: row.split("|")[1] for row in rows}
        self.assertEqual(status, {
            "2009-12-01": "processed",
            "2009-12-02": "processed",
            "2009-12-03": "not_processed",
        })

    def test_date_filter_returns_a_zero_summary_for_an_unprocessed_day(self):
        row = _psql(_render(summary(date(2009, 12, 3), date(2009, 12, 4))) + ";\n")[0].split("|")
        self.assertEqual(row[:3], ["0", "0", "0"])
        self.assertEqual(row[3:7], ["0.0000", "0.0000", "0.0000", "0.0000"])

    def test_chart_amounts_and_lightweight_coverage_match_warehouse(self):
        start, end = date(2009, 12, 1), date(2009, 12, 4)
        with_amounts = _psql(_render(date_status(start, end)) + ";")
        coverage = _psql(_render(date_status(start, end, include_amounts=False)) + ";")
        self.assertEqual(coverage, ["|".join(row.split("|")[:5]) for row in with_amounts])

        for codes in (None, ["85123A"], ["PB15-NO-MATCH"]):
            with self.subTest(codes=codes):
                chart = _psql(_render(daily_sales_amounts(start, end, stock_codes=codes)) + ";")
                predicate = "" if codes is None else " AND stock_code = " + _literal(codes[0])
                direct = _psql("""
                    SELECT full_date,
                           COALESCE(SUM(sales_amount) FILTER (WHERE record_status = 'sale'), 0)::numeric(38,4),
                           COALESCE(-SUM(sales_amount) FILTER (WHERE record_status = 'cancellation'), 0)::numeric(38,4),
                           COALESCE(SUM(sales_amount) FILTER (WHERE record_status IN ('sale','cancellation')), 0)::numeric(38,4)
                    FROM retail_dw.v_active_sales
                    WHERE full_date >= '2009-12-01' AND full_date < '2009-12-04'
                """ + predicate + " GROUP BY full_date ORDER BY full_date;")
                self.assertEqual(chart, direct)

    def test_product_and_country_filters_are_applied_before_aggregation(self):
        product = _psql(_render(summary(
            date(2009, 12, 1), date(2009, 12, 3), stock_codes=["85123A"]
        )) + ";\n")[0].split("|")
        direct_product = _psql(
            "SELECT COUNT(*),SUM(sales_amount) FROM retail_dw.v_active_sales "
            "WHERE full_date >= '2009-12-01' AND full_date < '2009-12-03' AND stock_code='85123A';\n"
        )[0].split("|")
        self.assertEqual([product[0], product[3]], direct_product)

        country = _psql(_render(summary(
            date(2009, 12, 1), date(2009, 12, 3), country_names=["Japan"]
        )) + ";\n")[0].split("|")
        direct_country = _psql(
            "SELECT COUNT(*),SUM(sales_amount) FROM retail_dw.v_active_sales "
            "WHERE full_date >= '2009-12-01' AND full_date < '2009-12-03' AND country_name='Japan';\n"
        )[0].split("|")
        self.assertEqual([country[0], country[3]], direct_country)

    def test_deterministic_dq11_fixture_keeps_reconciliation_and_gates_kpis(self):
        fixture = """
WITH lines(record_status, sales_amount, customer_key, invoice_no, review_status) AS (
  VALUES ('sale',10.0000::numeric,7,'S-1','clear'),
         ('sale',5.0000::numeric,7,'S-1','clear'),
         ('cancellation',-3.0000::numeric,7,'C-2','clear'),
         ('adjustment',-0.5000::numeric,0,'A-3','clear'),
         ('free_zero',0.0000::numeric,0,'F-4','clear'),
         ('sale',999.0000::numeric,8,'S-5','unresolved'),
         ('sale',88.0000::numeric,9,'S-6','unknown')
), result AS (
  SELECT count(*) FILTER (WHERE review_status='clear') AS eligible,
         count(*) FILTER (WHERE review_status='unresolved') AS review,
         count(*) FILTER (WHERE review_status='unknown') AS unknown_status,
         sum(sales_amount) FILTER (WHERE review_status='clear') AS signed_amount,
         sum(sales_amount) FILTER (WHERE review_status='clear' AND record_status='sale') AS gross,
         -sum(sales_amount) FILTER (WHERE review_status='clear' AND record_status='cancellation') AS cancellation,
         sum(sales_amount) FILTER (WHERE review_status='clear' AND record_status IN ('sale','cancellation')) AS net,
         count(DISTINCT invoice_no) FILTER (WHERE review_status='clear' AND record_status='sale') AS orders,
         count(DISTINCT customer_key) FILTER (WHERE review_status='clear' AND record_status='sale' AND customer_key<>0) AS customers
  FROM lines
)
SELECT eligible,review,unknown_status,signed_amount,gross,cancellation,net,orders,customers FROM result;
"""
        self.assertEqual(_psql(fixture)[0].split("|"), ["5", "1", "1", "11.5000", "15.0000", "3.0000", "12.0000", "1", "1"])

    def test_doc09_tc14_tc15_known_fixture_expected_aggregates(self):
        fixture = """
WITH lines(full_date,stock_code,country_name,customer_key,invoice_no,record_status,quantity,sales_amount) AS (
  VALUES ('2009-12-01'::date,'P1','UK',7,'I100','sale',2,10.0000::numeric),
         ('2009-12-01'::date,'P1','UK',7,'I100','sale',3,15.0000::numeric),
         ('2009-12-01'::date,'P2','Unknown',0,'I200','sale',1,30.0000::numeric),
         ('2009-12-01'::date,'P2','UK',7,'C300','cancellation',-1,-10.0000::numeric),
         ('2009-12-01'::date,'P3','Germany',0,'A400','adjustment',-2,-10.0000::numeric),
         ('2009-12-01'::date,'P3','Germany',0,'F500','free_zero',0,0.0000::numeric)
)
"""
        date_rows = _psql(fixture + "SELECT full_date,SUM(sales_amount) FILTER (WHERE record_status IN ('sale','cancellation')) FROM lines GROUP BY full_date;\n")
        self.assertEqual(date_rows, ["2009-12-01|45.0000"])
        product_rows = _psql(fixture + "SELECT stock_code,SUM(quantity) FILTER (WHERE record_status='sale') FROM lines GROUP BY stock_code HAVING stock_code IN ('P1','P2') ORDER BY stock_code;\n")
        self.assertEqual(product_rows, ["P1|5", "P2|1"])
        country_rows = _psql(fixture + "SELECT country_name,SUM(sales_amount) FILTER (WHERE record_status IN ('sale','cancellation')) FROM lines WHERE country_name IN ('UK','Unknown') GROUP BY country_name ORDER BY country_name;\n")
        self.assertEqual(country_rows, ["UK|15.0000", "Unknown|30.0000"])
        kpi = _psql(fixture + """
SELECT SUM(sales_amount) FILTER (WHERE record_status='sale'),
       -SUM(sales_amount) FILTER (WHERE record_status='cancellation'),
       SUM(sales_amount) FILTER (WHERE record_status IN ('sale','cancellation')),
       COUNT(DISTINCT invoice_no) FILTER (WHERE record_status='sale'),
       COUNT(DISTINCT customer_key) FILTER (WHERE record_status='sale' AND customer_key<>0)
FROM lines;
""")[0].split("|")
        self.assertEqual(kpi, ["55.0000", "10.0000", "45.0000", "2", "1"])

    def test_processing_status_fixture_includes_processed_empty_date(self):
        fixture = """
WITH dates(full_date) AS (
  VALUES ('2009-12-01'::date),('2009-12-02'::date),('2009-12-03'::date)
), committed(full_date,input_rows,accepted_rows) AS (
  VALUES ('2009-12-01'::date,4,4),('2009-12-02'::date,0,0)
)
SELECT d.full_date,
       CASE WHEN c.full_date IS NULL THEN 'not_processed'
            WHEN c.accepted_rows > 0 THEN 'processed'
            WHEN c.input_rows = 0 THEN 'processed_empty'
            ELSE 'processed_no_accepted' END
FROM dates d LEFT JOIN committed c USING (full_date) ORDER BY d.full_date;
"""
        self.assertEqual(_psql(fixture), [
            "2009-12-01|processed",
            "2009-12-02|processed_empty",
            "2009-12-03|not_processed",
        ])


if __name__ == "__main__":
    unittest.main()
