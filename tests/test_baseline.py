"""Small store days where we can calculate each answer by hand."""

import unittest
from pathlib import Path

import duckdb


class NoonRankingTest(unittest.TestCase):
    def test_cutoff_capacity_and_random_expectation(self):
        # Store 1 has six eligible items. The top five include two hits.
        # Product 6 ties for fifth and sells heavily after noon.
        # Product 7 is already unavailable.
        # Store 2 has one item, so both strategies have to pick it.
        with duckdb.connect() as db:
            db.execute("""
                CREATE VIEW train AS
                SELECT
                    store_id, product_id, DATE '2024-04-02' AS dt,
                    [CASE WHEN h = 10 THEN morning WHEN h = 12 THEN later
                          ELSE 0 END FOR h IN range(24)] AS hours_sale,
                    [IF(list_contains(missing, h), 1, 0) FOR h IN range(24)]
                        AS hours_stock_status
                FROM (VALUES
                    (1, 1, 6,   0, [12, 13, 14]),
                    (1, 2, 5,   0, [17]),
                    (1, 3, 4,   0, [18]),
                    (1, 4, 3,   0, []),
                    (1, 5, 2,   0, []),
                    (1, 6, 2, 100, [16]),
                    (1, 7, 9,   0, [11, 12]),
                    (2, 1, 1,   0, [13])
                ) AS items(store_id, product_id, morning, later, missing)
            """)
            sql = Path("sql/baseline.sql").read_text(encoding="utf-8")
            result = db.sql(sql)
            (row,) = result.fetchall()
            metrics = dict(zip(result.columns, row, strict=True))

        self.assertEqual(metrics["ties_at_cutoff"], 1)
        self.assertEqual(metrics["eligible_product_days"], 7)
        self.assertEqual(metrics["afternoon_stockouts"], 4)
        self.assertEqual(metrics["total_checks"], 6)
        self.assertEqual(metrics["bestseller_hits"], 3)
        self.assertAlmostEqual(metrics["expected_random_hits"], 3 * 5 / 6 + 1)
