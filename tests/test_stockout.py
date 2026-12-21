"""Small, hand-checkable cases for the operational ranking rule."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from stockout import features, rank
from backtest import measure


class StockoutTest(unittest.TestCase):
    def test_no_afternoon_or_future_leakage(self):
        data = {k: np.ones((30, 3)) for k in ("sales", "late_sales", "early_flags")}
        data["event"] = np.zeros((30, 3), dtype=bool)
        data["eligible"] = np.ones((30, 3), dtype=bool)
        before = features(data, 28)
        data["event"][28:] = True
        data["eligible"][29:] = False
        data["sales"][29] = 999
        after = features(data, 28)
        for key in before:
            np.testing.assert_array_equal(before[key], after[key])

    def test_ineligible_days_are_not_negative_examples(self):
        data = {k: np.ones((29, 2)) for k in ("sales", "late_sales", "early_flags")}
        data["eligible"] = np.zeros((29, 2), dtype=bool)
        data["eligible"][0:2, 0] = True
        data["event"] = np.ones((29, 2), dtype=bool)
        data["event"][1, 0] = False
        stats = features(data, 28)
        np.testing.assert_allclose(stats["risk_28d"], [0.5, 0.5])

    def test_independent_budgets_and_tie_break(self):
        stores = np.array([1, 0, 1, 1, 1, 1, 1])
        products = np.array([6, 9, 5, 4, 3, 2, 1])
        ranking = rank(stores, products, np.array([1, 0, 1, 2, 3, 4, 5]))
        np.testing.assert_array_equal(ranking, [6, 1, 5, 4, 3, 2, 1])
        result = measure(stores, np.array([1, 1, 0, 1, 0, 0, 1], dtype=bool), {"rule": ranking})
        self.assertEqual((result["checks"], result["events"], result["rule"]), (6, 4, 3))
        self.assertEqual(result["random"], 3.5)
        self.assertEqual(result["ceiling"], 4)
