"""Validate the offline model, its native visual bindings, and the metric denominators."""

import csv
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFINITION = ROOT / "powerbi/StockSight.Report/definition"


def rows(name):
    with (ROOT / "reports" / f"{name}.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def total(items, field):
    return sum(float(r[field]) for r in items)


class PowerBITests(unittest.TestCase):
    def test_daily_city_sums(self):
        data = rows("phase10/Noon")
        self.assertEqual(len(data), 7 * 18)
        for result in rows("phase8/holdout_daily"):
            daily = [r for r in data if r["DayLabel"] == result["date"][5:].replace("-", "/")]
            self.assertEqual(len({r["City"] for r in daily}), 18)
            for a, b in zip(("Eligible", "Events", "Checks", "ModelHits", "HistoryHits"),
                            ("eligible", "events", "checks", "lightgbm", "history")):
                self.assertEqual(total(daily, a), int(result[b]))

    def test_hourly_denominators(self):
        data = rows("phase10/Shelves")
        for result in rows("phase6/hourly"):
            hour = [r for r in data if int(r["HourLabel"][:2]) == int(result["hour_of_day"])]
            for a, b in zip(("Observations", "Flagged", "AtRisk", "NewFlags"),
                            ("observations", "flagged", "previously_available", "new_flags")):
                self.assertEqual(total(hour, a), int(result[b]))

    def test_demand_keeps_models_separate(self):
        for key, label in (("recorded_mean", "Recorded mean"), ("weekday", "Weekday blend"),
                           ("lightgbm", "LightGBM")):
            data = [r for r in rows("phase10/Demand") if r["Method"] == label]
            self.assertEqual(len(data), 14)
            error = next(r for r in rows("phase7/scores") if r["split"] == "test" and r["model"] == key)
            gap = next(r for r in rows("phase7/scenarios") if r["segment"] == "all" and r["model"] == key)
            self.assertEqual(total(data, "MaskedHours"), int(error["hours"]))
            self.assertEqual(total(data, "FlaggedHours"), int(gap["hours"]))
            self.assertAlmostEqual(total(data, "AbsoluteError") * 100 / total(data, "Actual"),
                                   float(error["store_day_wape_pct"]), places=5)
            self.assertAlmostEqual(total(data, "Estimated") - total(data, "Observed"),
                                   float(gap["net_gap"]), places=4)

    def test_scenario_reconciliation(self):
        data = rows("phase10/Budget")
        self.assertEqual(len(data), 11)
        for case in rows("phase9/scenarios"):
            item = data[int(case["cap"])]
            self.assertEqual(item["DailyLimit"], case["cap"])
            hits = int(item["ModelHits" if case["policy"] == "lightgbm" else "HistoryHits"])
            self.assertEqual(hits * int(case["success_pct"]) * 60 - int(item["Inspections"]) * 500,
                             int(case["net_inr"]) * 100)

    def test_report_bindings_and_layout(self):
        model = json.loads((ROOT / "powerbi/StockSight.SemanticModel/model.bim").read_bytes())
        fields = {(t["name"], f["name"]) for t in model["model"]["tables"]
                  for role in ("columns", "measures") for f in t[role]}
        pages = json.loads((DEFINITION / "pages/pages.json").read_bytes())["pageOrder"]
        self.assertEqual(len(pages), 4)
        for page in pages:
            boxes = []
            for path in (DEFINITION / "pages" / page).glob("visuals/*/visual.json"):
                obj = json.loads(path.read_bytes())
                pos = obj["position"]
                x, y = pos["x"], pos["y"]
                right, bottom = x + pos["width"], y + pos["height"]
                self.assertTrue(0 <= x < right <= 1280 and 0 <= y < bottom <= 720)
                for a, b, c, d in boxes:
                    self.assertTrue(x >= c or y >= d or right <= a or bottom <= b)
                boxes.append((x, y, right, bottom))
                for role in obj["visual"].get("query", {}).get("queryState", {}).values():
                    for p in role["projections"]:
                        ref = next(iter(p["field"].values()))
                        self.assertIn((ref["Expression"]["SourceRef"]["Entity"], ref["Property"]), fields)
            self.assertEqual(len(boxes), 9)


if __name__ == "__main__":
    unittest.main()
