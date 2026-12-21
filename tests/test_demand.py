"""Small cases for the timing and denominator choices in Phase 7."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demand import errors, history, masks, score


class DemandTests(unittest.TestCase):
    def test_no_target_or_future_information(self):
        sales = np.ones((30, 2, 2))
        flags = np.zeros_like(sales, dtype=bool)
        before = history(sales, flags, 28)
        sales[28:] = 999
        flags[28:] = True
        after = history(sales, flags, 28)
        for name in before:
            np.testing.assert_array_equal(before[name], after[name])

    def test_zero_sales_can_be_real_and_no_history_borrows_hour_mean(self):
        sales = np.full((28, 2, 1), 2.0)
        flags = np.zeros_like(sales, dtype=bool)
        flags[:, 0] = True
        sales[:, 0] = 999
        sales[0, 1] = 0
        stats = history(sales, flags, 28)
        self.assertEqual(stats["available_days"][0, 0], 0)
        self.assertAlmostEqual(stats["weekday"][0, 0], 54 / 28)
        self.assertAlmostEqual(stats["weekday"][1, 0], (6 + 4 * 54 / 28) / 8)

    def test_mask_replays_last_week_but_never_scores_a_real_stockout(self):
        flags = np.zeros((8, 1, 4), dtype=bool)
        flags[0, 0] = [True, True, False, False]
        flags[7, 0] = [False, True, True, False]
        hidden, actual = masks(flags, 7)
        self.assertEqual(hidden.tolist(), [[True, False, False, False]])
        self.assertFalse(np.any(hidden & actual))

    def test_cancellation_only_within_the_same_store_and_day(self):
        actual = np.array([2., 1., 3.])
        estimate = np.array([1., 2., 4.])
        stores = np.array([0, 0, 1])
        first = np.array(errors(actual, estimate, stores))
        second = errors(estimate, actual, stores)
        result = score(first + second)
        self.assertAlmostEqual(result["store_day_wape_pct"], 200 / 13)
        self.assertAlmostEqual(result["hour_wape_pct"], 600 / 13)
        self.assertAlmostEqual(result["bias_pct"], 0)
        with self.assertRaises(ValueError):
            score([1, 0, 1, 1, 1])
