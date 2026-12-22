"""Build the portable, aggregated inputs for the four report pages."""

import csv
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT = REPORTS / "phase10"


def write_result(db, name, sql):
    rows = db.sql(sql)
    with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(rows.columns)
        writer.writerows(rows.fetchall())


def extract(db):
    db.execute("SET threads = 3")
    db.read_parquet(str(ROOT / "data/raw/eval.parquet")).create_view("evaluation")
    db.read_parquet(str(ROOT / "data/raw/train.parquet")).create_view("training")
    db.read_parquet(str(ROOT / "data/derived/noon/*.parquet")).create_view("predictions")
    for name, file in {"errors": "phase7/daily_scores", "gaps": "phase7/daily_gaps",
                       "limits": "phase9/capacity", "categories": "phase6/categories"}.items():
        db.read_csv(str(REPORTS / f"{file}.csv"), header=True).create_view(name)

    write_result(db, "Noon", """
        SELECT strftime(p.dt, '%m/%d') AS DayLabel, 'City ' || e.city_id AS City,
               count(*) AS Eligible, count_if(p.event) AS Events,
               count_if(lightgbm_rank <= 5) AS Checks,
               count_if(lightgbm_rank <= 5 AND event) AS ModelHits,
               count_if(history_rank <= 5 AND event) AS HistoryHits
        FROM predictions p JOIN evaluation e
          ON e.store_id = p.store_id AND e.product_id = p.product_id AND e.dt::date = p.dt
        GROUP BY ALL ORDER BY 1, 2
    """)

    # Pool smaller categories by exposure, keeping all observations in totals.
    write_result(db, "Shelves", """
        WITH ranked AS (
            SELECT first_category_id, row_number() OVER (
                ORDER BY product_days DESC, first_category_id
            ) AS position FROM categories
        ), hours AS (
            SELECT CASE WHEN position <= 9 THEN 'Category ' || first_category_id
                        ELSE 'Other categories' END AS Category,
                   unnest(range(6, 22)) AS h,
                   unnest(hours_stock_status[7:22]) AS flag,
                   unnest(hours_stock_status[6:21]) AS prior_flag
            FROM training JOIN ranked USING (first_category_id)
        )
        SELECT printf('%02d:00', h) AS HourLabel, Category, count(*) AS Observations,
               sum(flag) AS Flagged, count_if(h > 6 AND prior_flag = 0) AS AtRisk,
               count_if(h > 6 AND prior_flag = 0 AND flag = 1) AS NewFlags
        FROM hours GROUP BY ALL ORDER BY 1, 2
    """)

    # Keep model comparisons separate. Masked test hours and real flags are distinct samples.
    write_result(db, "Demand", """
        SELECT strftime(e.date, '%m/%d') AS DayLabel,
               CASE e.model WHEN 'weekday' THEN 'Weekday blend'
                 WHEN 'lightgbm' THEN 'LightGBM' ELSE 'Recorded mean' END AS Method,
               e.hours AS MaskedHours, e.actual AS Actual,
               e.actual * e.store_day_wape_pct / 100 AS AbsoluteError,
               g.hours AS FlaggedHours, g.observed AS Observed, g.estimated AS Estimated
        FROM errors e JOIN gaps g USING (date, model)
        WHERE e.split = 'test' AND g.segment = 'all' ORDER BY 1, 2
    """)

    write_result(db, "Budget", """
        SELECT cap AS DailyLimit, max(checks) AS Inspections,
               max(hits) FILTER (WHERE policy = 'lightgbm') AS ModelHits,
               max(hits) FILTER (WHERE policy = 'history') AS HistoryHits
        FROM limits WHERE period = 'holdout' GROUP BY cap ORDER BY cap
    """)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as db:
        extract(db)
