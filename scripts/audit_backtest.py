"""Reconcile Phase 8 predictions to raw hours and optionally load them in PostgreSQL."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from backtest import OUT, save
from fetch_eval import EVAL, check_file
from fetch_train import TRAIN
from stockout import POLICIES


def verify(db):
    db.read_parquet(str(EVAL)).create_view("raw_eval")
    db.read_parquet(str(TRAIN.parents[1] / "derived" / "noon" / "*.parquet")).create_view("predictions")
    invalid = db.sql("""
        WITH eligible AS (
            SELECT dt::date AS dt, store_id, product_id,
                   round(list_sum(hours_sale[7:12]), 6) AS morning,
                   list_max(hours_stock_status[13:18]) = 1 AS outcome
            FROM raw_eval WHERE hours_stock_status[12] = 0
        )
        SELECT count(*) FROM eligible FULL JOIN predictions USING (dt, store_id, product_id)
        WHERE outcome IS DISTINCT FROM event OR morning IS DISTINCT FROM bestsellers
    """).fetchall()[0][0]
    sizes = db.sql("""
        SELECT count(*), count(DISTINCT (dt, store_id, product_id)) FROM predictions
    """).fetchall()[0]
    if invalid or sizes[0] != sizes[1]:
        raise ValueError("Candidate keys, morning totals or afternoon labels disagree")
    with (OUT / "holdout.csv").open(encoding="utf-8") as file:
        expected = {row["policy"]: row for row in csv.DictReader(file)}
    for policy in POLICIES:
        result = db.sql(f"""
            WITH reranked AS (
                SELECT *, row_number() OVER (
                    PARTITION BY dt, store_id ORDER BY {policy} DESC, product_id
                ) AS pos FROM predictions
            )
            SELECT count_if(pos != {policy}_rank), count_if(pos <= 5),
                   count_if(pos <= 5 AND event), count_if(event) FROM reranked
        """).fetchall()[0]
        row = expected[policy]
        if result != (0, int(row["checks"]), int(row["hits"]), int(row["events"])):
            raise ValueError(f"Ranking or totals disagree for {policy}")
    print("Verified unique keys, eligibility, morning sales, events and all four rankings")
    return expected


def compare(db):
    result = db.sql("""
        WITH stores AS (
            SELECT store_id, count_if(event AND lightgbm_rank <= 5) AS model_hits,
                   count_if(event AND history_rank <= 5) AS history_hits
            FROM predictions GROUP BY store_id
        )
        SELECT model_hits - history_hits AS extra_hits, count(*) AS stores
        FROM stores GROUP BY extra_hits ORDER BY extra_hits
    """)
    save("store_deltas.csv", [dict(zip(result.columns, r)) for r in result.fetchall()])
    for policy in ("history", "logistic", "lightgbm"):
        values = db.sql(f"""
            SELECT avg(({policy}-event::int)^2), avg({policy}), avg(event::int),
                   avg({policy}) FILTER (WHERE {policy}_rank <= 5),
                   avg(event::int) FILTER (WHERE {policy}_rank <= 5) FROM predictions
        """).fetchall()[0]
        print(policy, "Brier, mean, observed, selected mean, precision:", values)


def publish(db, expected):
    from load_warehouse import connect, execute

    with TemporaryDirectory() as folder, connect() as pg:
        execute(pg, "11_noon_backtest.sql")
        path = Path(folder) / "noon.csv"
        db.execute("COPY predictions TO ? (FORMAT CSV, HEADER false)", [str(path)])
        with path.open("rb") as file, pg.cursor() as cursor:
            with cursor.copy("COPY stage_noon FROM STDIN WITH (FORMAT CSV)") as copy:
                while chunk := file.read(1024 * 1024):
                    copy.write(chunk)
        pg.execute("""
            INSERT INTO warehouse.fact_noon_backtest SELECT * FROM stage_noon
            ON CONFLICT (dt, store_id, product_id) DO NOTHING
        """)
        if pg.execute("""
            SELECT EXISTS (SELECT * FROM stage_noon EXCEPT SELECT * FROM warehouse.fact_noon_backtest)
        """).fetchone()[0]:
            raise ValueError("A previous run contains different predictions")
        actual = pg.execute("""
            SELECT sum(eligible), sum(events), sum(checks), sum(bestseller_hits),
                   sum(history_hits), sum(logistic_hits), sum(model_hits)
            FROM reporting.noon_backtest
        """).fetchone()
        target = [int(expected["lightgbm"][k]) for k in ("eligible", "events", "checks")]
        if list(actual) != target + [int(expected[p]["hits"]) for p in POLICIES]:
            raise ValueError("Warehouse totals disagree")
    print("PostgreSQL verified:", *actual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warehouse", action="store_true")
    args = parser.parse_args()
    check_file(EVAL)
    with duckdb.connect() as connection:
        totals = verify(connection)
        compare(connection)
        if args.warehouse:
            publish(connection, totals)
