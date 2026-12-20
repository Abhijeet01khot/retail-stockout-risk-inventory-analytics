"""Run a StockSight query from the repository root."""

import argparse
from pathlib import Path

import duckdb

from fetch_train import TRAIN, verify


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", type=Path, help="SQL file returning a single row of metrics")
    args = parser.parse_args()
    verify(TRAIN)
    sql = args.query.read_text(encoding="utf-8")
    with duckdb.connect() as db:
        db.execute("CREATE VIEW train AS SELECT * FROM 'data/raw/train.parquet'")
        result = db.sql(sql)
        (row,) = result.fetchall()
        for name, value in zip(result.columns, row, strict=True):
            print(f"{name:26} {value}")


if __name__ == "__main__":
    main()
