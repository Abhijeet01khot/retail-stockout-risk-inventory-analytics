"""Reproduce the Wednesday estimate for store 564 and product 129 by hand."""

from datetime import date, timedelta

import duckdb

from fetch_train import TRAIN, verify


def main():
    verify(TRAIN)
    target = date(2024, 6, 12)
    with duckdb.connect() as db:
        db.read_parquet(str(TRAIN)).create_view("train")
        rows = db.execute("""
            SELECT dt::date, hours_sale[17], hours_stock_status[17]
            FROM train
            WHERE store_id = 564 AND product_id = 129
              AND dt::date BETWEEN ? AND ?
            ORDER BY dt
        """, [target - timedelta(days=28), target]).fetchall()

    history, outcome = rows[:-1], rows[-1]
    if len(history) != 28 or outcome[0] != target or outcome[2] != 1:
        raise ValueError("Worked example no longer matches the training snapshot")

    available = []
    wednesdays = []
    for day, quantity, flag in history:
        if flag == 0:
            available.append(quantity)
            if day.weekday() == target.weekday():
                wednesdays.append(quantity)
            print(day, "available sales", quantity)

    baseline = sum(row[1] for row in history) / len(history)
    typical = sum(available) / len(available)
    blended = (sum(wednesdays) + 4 * typical) / (len(wednesdays) + 4)
    print(f"Recorded average: {baseline:.6f}")
    print(f"Available average: {typical:.6f}")
    print(f"Available Wednesdays: {len(wednesdays)}")
    print(f"Weekday blend: {blended:.6f}")
    print(f"Observed during flag: {outcome[1]:.6f}")
    print(f"Modeled difference: {blended - outcome[1]:.6f}")


if __name__ == "__main__":
    main()
