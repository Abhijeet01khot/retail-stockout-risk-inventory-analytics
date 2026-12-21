"""Export the Phase 6 PostgreSQL diagnostics for the pinned training snapshot."""

import csv
from pathlib import Path

from psycopg.rows import dict_row

from load_warehouse import connect

OUT = Path(__file__).resolve().parents[1] / "reports" / "phase6"

QUERIES = {
    "availability": "SELECT * FROM reporting.availability_summary",
    "hourly": "SELECT * FROM reporting.hourly_availability ORDER BY hour_of_day",
    "categories": """
        SELECT * FROM reporting.category_availability
        ORDER BY flagged_hours DESC, first_category_id
    """,
    "stores": """
        SELECT * FROM reporting.store_priority
        JOIN reporting.store_capacity USING (store_id)
        ORDER BY blocks_above_peers DESC, gap_hours DESC NULLS LAST, store_id
    """,
    "promotions": "SELECT * FROM reporting.promotion_comparison ORDER BY method",
    "recurrence": """
        WITH ranked AS (
            SELECT *, row_number() OVER (ORDER BY flagged_hours DESC, store_id, product_id) AS pos
            FROM reporting.product_recurrence
        )
        SELECT count(*) AS pairs, sum(flagged_days) AS affected_product_days,
               sum(full_days) AS full_window_days,
               count(*) FILTER (WHERE flagged_days >= 45) AS pairs_affected_half_the_days,
               sum(flagged_hours) FILTER (WHERE pos <= 10000) AS top_fifth_hours,
               min(pos) FILTER (WHERE cumulative_pct >= 80) AS pairs_to_reach_80_pct
        FROM ranked
    """,
}


def validate(results):
    """Check coverage, time boundaries and consistency with earlier phase totals."""
    totals, = results["availability"]
    hours = results["hourly"]
    categories = results["categories"]
    stores = results["stores"]
    checks = {
        "trading hours": [h["hour_of_day"] for h in hours] == list(range(6, 22)),
        "opening boundary": hours[0]["transition_pct"] is None,
        "previous hour": all(
            cur["previously_available"] == prev["observations"] - prev["flagged"]
            for prev, cur in zip(hours, hours[1:])
        ),
        "noon eligibility": hours[6]["previously_available"] == 3948454,
        "coverage": totals["product_hours"] == 72000000,
        "run count": totals["visible_runs"] == 2121376,
        "category coverage": sum(c["product_days"] for c in categories) == 4500000,
        "flag reconciliation": (
            sum(s["flagged_hours"] for s in stores)
            == sum(c["flagged_hours"] for c in categories)
            == totals["flagged_hours"] == 14311536
        ),
        "store coverage": len(stores) == 898 and all(s["days_observed"] == 90 for s in stores),
        "five-check ceiling": sum(s["beyond_five"] for s in stores) == 533920,
        "promotion coverage": {r["method"]: r["product_days"] for r in results["promotions"]}
            == {"pooled": 4500000, "matched_1": 3177068, "matched_3": 1989704},
        "pair coverage": results["recurrence"][0]["pairs"] == 50000,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError(f"Diagnostic checks failed: {failed}")
    print(f"{len(checks)} diagnostic checks passed")


def main():
    results = {}
    with connect() as db, db.cursor(row_factory=dict_row) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for name, query in QUERIES.items():
            print(f"Reading {name}", flush=True)
            results[name] = cur.execute(query).fetchall()
    validate(results)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in results.items():
        with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
