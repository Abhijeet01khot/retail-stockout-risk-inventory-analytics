"""Rebuild the five picks from exported scores for store 86 on June 26."""

import csv
from pathlib import Path


def main():
    path = Path(__file__).resolve().parents[1] / "reports" / "phase8" / "store86.csv"
    with path.open(encoding="utf-8") as file:
        products = list(csv.DictReader(file))

    def priority(row):
        return -float(row["lightgbm"]), int(row["product_id"])

    ranked = sorted(products, key=priority)
    picks = ranked[:5]
    for row in picks:
        print(row["product_id"], f'{float(row["lightgbm"]):.2%}')

    # Only now reveal each answer.
    events = {r["product_id"] for r in products if r["event"] == "True"}
    selected = {r["product_id"] for r in picks}
    hits = selected & events
    print("Hits:", sorted(hits))
    print(f"Precision: {len(hits) / len(picks):.1%}")
    if events:
        print(f"Recall: {len(hits) / len(events):.1%}")


if __name__ == "__main__":
    main()
