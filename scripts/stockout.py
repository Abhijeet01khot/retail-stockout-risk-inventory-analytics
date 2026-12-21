"""Noon features, daily ranking and fitting for the five-check policy."""

import duckdb
import lightgbm as lgb
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

N_PAIRS = 50_000
LOOKBACK = 28
POLICIES = ("bestsellers", "history", "logistic", "lightgbm")


def read_days(path, start, days):
    """Return daily arrays with the same store-product order on every date."""
    with duckdb.connect() as db:
        db.execute("SET threads = 3")
        db.read_parquet(str(path)).create_view("source")
        data = db.sql("""
            SELECT dt::date AS day, store_id, product_id,
                   round(list_sum(hours_sale[7:12]), 6) AS sales,
                   round(list_sum(hours_sale[11:12]), 6) AS late_sales,
                   list_sum(hours_stock_status[7:11])::int AS early_flags,
                   hours_stock_status[12] = 0 AS eligible,
                   list_contains(hours_stock_status[13:18], 1) AS event,
                   length(hours_sale) = 24 AND list_count(hours_sale) = 24
                   AND length(hours_stock_status) = 24 AND list_count(hours_stock_status) = 24
                   AND list_has_all([0,1], hours_stock_status) AS valid
            FROM source ORDER BY day, store_id, product_id
        """).fetchnumpy()

    if any(np.ma.is_masked(v) for v in data.values()) or not data.pop("valid").all():
        raise ValueError("Missing values or malformed hourly lists")
    dates = np.datetime64(start) + np.arange(days)
    if not np.array_equal(data.pop("day"), np.repeat(dates, N_PAIRS)):
        raise ValueError("Unexpected daily coverage")
    arrays = {k: v.reshape(days, N_PAIRS) for k, v in data.items()}
    for key in ("store_id", "product_id"):
        if not np.all(arrays[key] == arrays[key][0]):
            raise ValueError("Store-product order changed across dates")
    store, product = arrays["store_id"][0], arrays["product_id"][0]
    if np.any((np.diff(store) == 0) & (np.diff(product) == 0)):
        raise ValueError("Duplicate store-product keys")
    return arrays


def features(data, day):
    """Every index references a completed date or the current morning."""
    if day < LOOKBACK:
        raise ValueError("Four full weeks required")
    past = slice(day - LOOKBACK, day)
    eligible = data["eligible"][past]
    hits = eligible & data["event"][past]
    prior = hits.sum() / eligible.sum()

    def rate(window):
        return (hits[window].sum(0) + 5 * prior) / (eligible[window].sum(0) + 5)

    morning = data["sales"][day]
    typical = data["sales"][past].mean(0)
    return {
        "sales": morning,
        "last_two_hours": data["late_sales"][day],
        "early_flags": data["early_flags"][day],
        "usual_sales": typical,
        "sales_difference": morning - typical,
        "risk_28d": rate(slice(None)),
        "risk_7d": rate(slice(-7, None)),
        "risk_weekday": rate(slice(None, None, 7)),
        "available_share": eligible.mean(0),
        "yesterday_event": hits[-1].astype(float),
        "yesterday_eligible": eligible[-1].astype(float),
        "weekday": np.full_like(morning, (day + 3) % 7),  # 28 March 2024 was Thursday
    }


def matrix(columns, rows):
    return np.column_stack([v[rows] for v in columns.values()])


def fit(data, cutoff):
    rng = np.random.default_rng(42)
    blocks, labels = [], []
    for day in range(LOOKBACK, cutoff):
        pool = np.flatnonzero(data["eligible"][day])
        sample = rng.choice(pool, min(10_000, pool.size), replace=False)
        blocks.append(matrix(features(data, day), sample))
        labels.append(data["event"][day, sample])
    x, y = np.vstack(blocks), np.concatenate(labels)
    logistic = make_pipeline(StandardScaler(), LogisticRegression(max_iter=300))
    with threadpool_limits(limits=2):
        logistic.fit(x, y)
    trees = lgb.LGBMClassifier(objective="binary", n_estimators=100, learning_rate=0.06,
                               num_leaves=24, min_child_samples=200, n_jobs=3,
                               random_state=42, deterministic=True, force_col_wise=True,
                               verbosity=-1)
    trees.fit(x, y)
    return logistic, trees


def rank(store, product, score):
    """Rank within each store, highest score first. Ties go to lower product ID."""
    order = np.lexsort((product, -score, store))
    sorted_store = store[order]
    starts = np.r_[0, np.flatnonzero(np.diff(sorted_store)) + 1]
    positions = np.arange(len(order))
    ranks = np.empty_like(order)
    ranks[order] = 1 + positions - np.repeat(starts, np.diff(np.r_[starts, len(order)]))
    return ranks


def predict_day(data, day, models):
    rows = np.flatnonzero(data["eligible"][day])
    columns = features(data, day)
    x = matrix(columns, rows)
    logistic, trees = models
    scores = {
        "bestsellers": columns["sales"][rows],
        "history": columns["risk_28d"][rows],
        "logistic": logistic.predict_proba(x)[:, 1],
        "lightgbm": trees.booster_.predict(x, num_threads=3),
    }
    return rows, scores
