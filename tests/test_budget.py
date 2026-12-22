"""Hand calculations and independent checks of the published capacity tables."""

import csv
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from budget import CAPS, OUT, choose, curve, net, scenarios


class BudgetTests(unittest.TestCase):
    def test_local_cap_and_outside_rank(self):
        # The second store has a single product. Rank 11 is never selected.
        ranks = np.array([1, 2, 3, 1, 11])
        labels = np.array([True, False, True, False, True])
        values = curve(ranks, labels)
        for k in CAPS:
            self.assertEqual(tuple(values[k]), ((ranks <= k).sum(), ((ranks <= k) & labels).sum()))
        self.assertEqual(tuple(values[2]), (3, 1))

    def test_cost_is_paid_even_on_misses(self):
        self.assertEqual(net(10, 4, 20), -200)
        self.assertEqual(net(10, 0, 20), -5000)
        self.assertEqual(net(10, 4, 0), -5000)
        self.assertEqual(net(0, 0, 0), 0)

    def test_no_hindsight_and_smaller_cap_on_tie(self):
        rows = [dict(period="development", cap=k, checks=k, hits=int(k > 0)) for k in (2, 1, 0)]
        rows.append(dict(period="holdout", cap=9, checks=9, hits=9))
        self.assertEqual(choose(rows, 20), 1)
        self.assertEqual(choose(rows, 20, margin=25), 0)

    def test_reported_scenarios(self):
        with (OUT / "capacity.csv").open() as file:
            rows = list(csv.DictReader(file))
        for row in rows:
            for key in ("checks", "hits", "cap", "events"):
                row[key] = int(row[key])
        records = list(scenarios(rows))
        selected = [r["cap"] for r in records if r["selected"] and r["policy"] == "lightgbm"]
        self.assertEqual(selected, [0, 4, 10])
        self.assertEqual(len(records), 66)
        with (OUT / "scenarios.csv").open() as file:
            published = list(csv.DictReader(file))
        self.assertEqual(published, [{k: str(v) if v is not None else "" for k, v in r.items()}
                                     for r in records])


if __name__ == "__main__":
    unittest.main()
