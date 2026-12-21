"""Historical forecasts of normalized sales for one store-product-hour at a time."""

from datetime import date, timedelta

import duckdb
import lightgbm as lgb
import numpy as np

START = date(2024, 3, 28)
LOOKBACK, VALID, TEST, END = 28, 62, 76, 90
MODELS = ("recorded_mean", "weekday", "lightgbm")


def read_panel(path):
    """Build aligned [day, store-product, trading hour] arrays from the audited file."""
    sales = np.empty((END, 50_000, 16), dtype=np.float64)
    flags = np.empty_like(sales, dtype=bool)
    with duckdb.connect() as db:
        db.execute("SET threads = 3")
        db.read_parquet(str(path)).create_view("train")
        # Read primitive columns in batches to avoid millions of Python lists.
        for first in range(0, END, 10):
            columns = ", ".join(
                f"hours_sale[{h + 7}] AS y{h}, hours_stock_status[{h + 7}] AS f{h}"
                for h in range(16)
            )
            rows = db.sql(f"""
                SELECT store_id, product_id, dt::date - DATE '{START}' AS day_no, {columns}
                FROM train
                WHERE dt::date - DATE '{START}' BETWEEN {first} AND {first + 9}
                ORDER BY day_no, store_id, product_id
            """).fetchnumpy()
            if first == 0:
                stores = rows["store_id"][:50_000].copy()
                products = rows["product_id"][:50_000].copy()
            if not (np.array_equal(rows["day_no"], np.repeat(np.arange(first, first + 10), 50_000))
                    and np.all(rows["store_id"].reshape(10, -1) == stores)
                    and np.all(rows["product_id"].reshape(10, -1) == products)):
                raise ValueError("Date or store-product alignment changed")
            for h in range(16):
                sales[first:first + 10, :, h] = rows[f"y{h}"].reshape(10, -1)
                flags[first:first + 10, :, h] = rows[f"f{h}"].reshape(10, -1)
    if flags.sum() != 14_311_536 or flags[TEST:].sum() != 2_105_235:
        raise ValueError("Hourly flags disagree with PostgreSQL")
    return sales, flags, stores, products


def history(sales, flags, day):
    """Only days strictly before the forecast date may contribute features."""
    if day < LOOKBACK:
        raise ValueError("Need four complete weeks of history")
    y = sales[day - LOOKBACK:day]
    available = ~flags[day - LOOKBACK:day]
    count = available.sum(axis=0)
    total = np.sum(y, axis=0, where=available)
    # When a pair has no available observations, borrow the overall hour mean.
    hour_count = count.sum(axis=0)
    if np.any(hour_count == 0):
        raise ValueError("No available history anywhere for a trading hour")
    pool = total.sum(axis=0) / hour_count
    typical = np.divide(total, count, out=np.broadcast_to(pool, count.shape).copy(),
                        where=count > 0)
    same_count = available[::7].sum(axis=0)
    same_total = np.sum(y[::7], axis=0, where=available[::7])
    weekday = (same_total + 4 * typical) / (same_count + 4)
    recent_count = available[-7:].sum(axis=0)
    recent_total = np.sum(y[-7:], axis=0, where=available[-7:])
    recent = (recent_total + 4 * typical) / (recent_count + 4)
    return {"recorded_mean": y.mean(axis=0), "typical": typical, "weekday": weekday,
            "recent": recent, "available_days": count, "same_days": same_count,
            "recent_days": recent_count}


def features(stats, pair, hour, day):
    dow = (START + timedelta(days=day)).weekday()
    columns = [pair_values[pair, hour] for pair_values in stats.values()]
    return np.column_stack([*columns, hour + 6, np.full(len(pair), dow)])


def fit(sales, flags):
    rng = np.random.default_rng(42)
    inputs, labels = [], []
    for day in range(LOOKBACK, VALID):
        available = np.flatnonzero(~flags[day])
        sample = rng.choice(available, size=24_000, replace=False)
        pair, hour = np.unravel_index(sample, flags[day].shape)
        inputs.append(features(history(sales, flags, day), pair, hour, day))
        labels.append(sales[day, pair, hour])
    data = lgb.Dataset(np.vstack(inputs), label=np.concatenate(labels))
    settings = dict(objective="poisson", learning_rate=0.08, num_leaves=24,
                    min_data_in_leaf=200, seed=42, num_threads=3, verbosity=-1,
                    deterministic=True, force_col_wise=True)
    return lgb.train(settings, data, num_boost_round=90)


def predict(model, stats, pair, hour, day):
    return {
        "recorded_mean": stats["recorded_mean"][pair, hour],
        "weekday": stats["weekday"][pair, hour],
        "lightgbm": model.predict(features(stats, pair, hour, day), num_threads=3),
    }


def masks(flags, day):
    # Replay last week's stockout pattern where today's sales are observable.
    return flags[day - 7] & ~flags[day], flags[day]


def errors(actual, estimate, store):
    """Summaries that can be added across dates without averaging percentages."""
    residual = estimate - actual
    store_residual = np.bincount(store, weights=residual)
    return (len(actual), actual.sum(), residual.sum(), np.abs(residual).sum(),
            np.abs(store_residual).sum())


def score(totals):
    n, actual, error, absolute, store_absolute = totals
    if n == 0 or actual == 0:
        raise ValueError("No observations or zero actual volume for scoring")
    return {"hours": int(n), "actual": actual, "mae": absolute / n,
            "hour_wape_pct": 100 * absolute / actual,
            "store_day_wape_pct": 100 * store_absolute / actual,
            "bias_pct": 100 * error / actual}
