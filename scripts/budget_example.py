"""Price one additional inspection per store using only the saved CSV."""

import csv
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "reports" / "phase9" / "capacity.csv"
with path.open() as file:
    rows = {int(r["cap"]): r for r in csv.DictReader(file)
            if r["period"] == "holdout" and r["policy"] == "lightgbm"}

extra_checks = int(rows[5]["checks"]) - int(rows[4]["checks"])
extra_hits = int(rows[5]["hits"]) - int(rows[4]["hits"])
labor = extra_checks * 5
benefit = extra_hits * 0.20 * 60
print(f"Additional checks: {extra_checks:,} | Additional hits: {extra_hits:,}")
print(f"Modeled change: INR {benefit - labor:,.0f}")
print(f"Break-even success rate: {labor / (extra_hits * 60):.2%}")
