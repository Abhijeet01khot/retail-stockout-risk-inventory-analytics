"""Optional PostgreSQL detail for the June 12–25 historical replay."""

import csv
from itertools import repeat

import numpy as np

from demand import MODELS
from load_warehouse import connect, execute


def write_day(file, date, stores, products, hours, support, guesses):
    csv.writer(file).writerows(zip(stores, repeat(date, len(stores)), products, hours, support,
                                   *(guesses[k] for k in MODELS), strict=True))


def publish(file, summary):
    file.seek(0)
    with connect() as db:
        execute(db, "10_demand.sql")
        with db.cursor() as cursor:
            with cursor.copy("COPY stage_estimates FROM STDIN WITH (FORMAT CSV)") as copy:
                while chunk := file.read(1024 * 1024):
                    copy.write(chunk)
        db.execute("""
            INSERT INTO warehouse.fact_demand_estimates AS e
            SELECT * FROM stage_estimates
            ON CONFLICT (store_id, sales_date, product_id, hour_of_day) DO UPDATE
            SET available_days = excluded.available_days, recorded_mean = excluded.recorded_mean,
                weekday = excluded.weekday, lightgbm = excluded.lightgbm
            WHERE (e.available_days, e.recorded_mean, e.weekday, e.lightgbm)
               IS DISTINCT FROM (excluded.available_days, excluded.recorded_mean,
                                 excluded.weekday, excluded.lightgbm)
        """)
        actual = db.execute("""
            SELECT count(*), count(*) FILTER (WHERE NOT flagged), sum(observed),
                   sum(recorded_mean), sum(weekday), sum(lightgbm)
            FROM reporting.demand_scenarios
        """).fetchone()
        wanted = [row["estimated"] for row in summary if row["segment"] == "all"]
        if actual[:2] != (2_105_235, 0) or not np.allclose(
                np.array(actual[2:], dtype=float), [11006.36, *wanted], atol=0.001, rtol=0):
            raise ValueError("PostgreSQL coverage or estimate totals disagree")
    print("Verified PostgreSQL rows:", actual[0])
