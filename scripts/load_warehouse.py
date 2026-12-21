"""Load the immutable FreshRetailNet training snapshot into PostgreSQL."""

from decimal import Decimal
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import psycopg

from fetch_train import TRAIN, verify

SQL = Path(__file__).resolve().parents[1] / "sql" / "postgres"


def connect():
    if dsn := os.getenv("STOCKSIGHT_DSN"):
        return psycopg.connect(dsn)
    from local_pg import HOST, PORT, PASSFILE
    return psycopg.connect(host=HOST, port=PORT, dbname="stocksight",
                           user="stocksight", passfile=str(PASSFILE))


def execute(db, filename):
    print(filename, flush=True)
    db.execute((SQL / filename).read_text(encoding="utf-8"))


def copy_source(db):
    query = (SQL / "export.duckdb.sql").read_text(encoding="utf-8").strip()
    with TemporaryDirectory() as folder:
        csv = Path(folder) / "stage.csv"
        with duckdb.connect() as source:
            source.read_parquet(str(TRAIN)).create_view("train")
            source.execute(f"COPY ({query}) TO ? (FORMAT CSV, HEADER false)", [str(csv)])
        print("Copying training rows to temporary staging", flush=True)
        with csv.open("rb") as file, db.cursor() as cursor:
            with cursor.copy("COPY stage_daily FROM STDIN WITH (FORMAT CSV)") as copy:
                while chunk := file.read(1024 * 1024):
                    copy.write(chunk)


def check_snapshot(db):
    counts = db.execute("""
        SELECT (SELECT count(*) FROM warehouse.dim_store),
               (SELECT count(*) FROM warehouse.dim_product),
               (SELECT count(*) FROM warehouse.dim_date),
               (SELECT count(*) FROM warehouse.dim_hour),
               (SELECT count(*) FROM warehouse.fact_weather),
               count(*), sum(daily_sales), sum(stockout_hours)
        FROM warehouse.fact_product_day
    """).fetchone()
    print("Stores, products, dates, hours, weather rows, daily rows, sales, stockout hours:")
    print(*counts)
    if counts[:6] != (898, 865, 90, 24, 80820, 4500000):
        raise ValueError("Snapshot row counts differ from the audited training split")
    if counts[6] * 1000 != 4493660787 or counts[7] != 14311536:
        raise ValueError("Sales or stockout hours differ from the source")


def check_benchmark(db):
    # Recompute the independent Phase 4 results directly from the Parquet file.
    expected = {}
    with duckdb.connect() as source:
        source.read_parquet(str(TRAIN)).create_view("train")
        for name in ("baseline.sql", "capacity.sql"):
            result = source.sql((SQL.parent / name).read_text(encoding="utf-8"))
            (row,) = result.fetchall()
            expected.update(zip(result.columns, row, strict=True))

    cursor = db.execute("SELECT * FROM reporting.benchmark")
    for field, actual in zip(cursor.description, cursor.fetchone(), strict=True):
        reference = round(Decimal(str(expected[field.name])), 2)
        if actual != reference:
            raise ValueError(f"{field.name}: PostgreSQL {actual}, DuckDB {reference}")
        print(f"{field.name:28} {actual}")


def main():
    verify(TRAIN)
    with connect() as db:
        exists = db.execute(
            "SELECT to_regclass('warehouse.fact_product_day') IS NOT NULL"
        ).fetchone()[0]
        if not exists:
            execute(db, "01_stage.sql")
            copy_source(db)
            execute(db, "02_dimensions.sql")
            execute(db, "03_facts.sql")
        else:
            print("Snapshot already loaded. Checking existing tables.")
        check_snapshot(db)
        execute(db, "04_reporting.sql")
        check_benchmark(db)
        execute(db, "06_availability.sql")
        execute(db, "07_store_priority.sql")
        execute(db, "08_promotions.sql")
    print("Warehouse verified and committed.")


if __name__ == "__main__":
    main()
