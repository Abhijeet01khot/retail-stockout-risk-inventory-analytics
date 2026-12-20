"""Run a StockSight query from the repository root."""

import argparse
import csv
import sys
from pathlib import Path

import duckdb

from fetch_train import TRAIN, verify


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", type=Path, help="SQL file returning a table or a summary")
    args = parser.parse_args()
    verify(TRAIN)
    sql = args.query.read_text(encoding="utf-8")
    with duckdb.connect() as db:
        db.execute("CREATE VIEW train AS SELECT * FROM 'data/raw/train.parquet'")
        result = db.sql(sql)
        rows = result.fetchall()
        if len(rows) == 1:
            for name, value in zip(result.columns, rows[0], strict=True):
                print(f"{name:26} {value}")
        else:
            writer = csv.writer(sys.stdout, lineterminator="\n")
            writer.writerow(result.columns)
            writer.writerows(rows)


if __name__ == "__main__":
    main()
