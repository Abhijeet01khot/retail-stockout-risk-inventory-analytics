"""Run development folds, or replay the untouched publisher split after selection."""

import argparse
import csv
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np

from fetch_train import TRAIN, verify
from fetch_eval import EVAL, check_file
from stockout import POLICIES, features, fit, predict_day, rank, read_days

START = date(2024, 3, 28)
OUT = Path(__file__).resolve().parents[1] / "reports" / "phase8"


def save(name, records):
    with (OUT / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys(), lineterminator="\n")
        writer.writeheader()
        for row in records:
            writer.writerow({k: round(v, 8) if isinstance(v, float) else v for k, v in row.items()})


def measure(store, event, ranks):
    sizes = np.bincount(store)
    events = np.bincount(store, weights=event)
    slots = np.minimum(sizes, 5)
    chances = slots / np.maximum(sizes, 1)
    hits = {"random": (events * chances).sum()}
    for name, positions in ranks.items():
        picked = positions <= 5
        if not np.array_equal(np.bincount(store[picked], minlength=len(sizes)), slots):
            raise ValueError("Unequal check budgets")
        hits[name] = int(event[picked].sum())
    return dict(eligible=len(event), events=int(event.sum()), checks=int(slots.sum()),
                ceiling=int(np.minimum(events, slots).sum()), **hits)


def summarize(period, rows):
    totals = {key: sum(row[key] for row in rows) for key in rows[0] if key != "date"}
    return [dict(period=period, policy=name, eligible=totals["eligible"],
                 events=totals["events"], checks=totals["checks"], hits=totals[name],
                 max_hits=totals["ceiling"],
                 precision_pct=100 * totals[name] / totals["checks"],
                 recall_pct=100 * totals[name] / totals["events"])
            for name in ("random", *POLICIES)]


def replay(data, cutoff, directory=None):
    print("Fitting through", START + timedelta(days=cutoff - 1), flush=True)
    models = fit(data, cutoff)
    records = []
    for day in range(cutoff, cutoff + 7):
        dt = (START + timedelta(days=day)).isoformat()
        rows, scores = predict_day(data, day, models)
        store = data["store_id"][day, rows]
        product = data["product_id"][day, rows]
        ranks = {k: rank(store, product, v) for k, v in scores.items()}
        # Reveal the labels only after ranking.
        event = data["event"][day, rows]
        records.append(dict(date=dt, **measure(store, event, ranks)))
        if directory is not None:
            write_detail(directory, dt, store, product, event, scores, ranks)
    return records, models


def write_detail(directory, dt, store, product, event, scores, ranks):
    # Keep the full candidate list locally so other capacity budgets can be replayed.
    with duckdb.connect() as db:
        db.register("picks", {"store_id": store, "product_id": product, "event": event,
                              **scores, **{k + "_rank": v for k, v in ranks.items()}})
        db.execute(f"COPY (SELECT DATE '{dt}' AS dt, * FROM picks) TO ? (FORMAT PARQUET)",
                   [str(directory / f"{dt}.parquet")])


def development(train):
    daily, table = [], []
    for fold in (69, 76, 83):
        records, _ = replay(train, fold)
        daily.extend(records)
        table.extend(summarize(records[0]["date"], records))
    table.extend(summarize("pooled", daily))
    save("development_daily.csv", daily)
    save("development.csv", table)
    totals = {k: sum(row[k] for row in daily) for k in POLICIES}
    selection = dict(policy=max(POLICIES, key=totals.get),
                     comparator=max(POLICIES[:2], key=totals.get))
    save("selection.csv", [selection])
    print(selection, totals)


def evaluate(train):
    with (OUT / "selection.csv").open(encoding="utf-8") as file:
        selected, = csv.DictReader(file)
    check_file(EVAL)
    later = read_days(EVAL, START + timedelta(days=90), 7)
    for key in ("store_id", "product_id"):
        if not np.array_equal(train[key][0], later[key][0]):
            raise ValueError("Publisher split has different store-product pairs")
    data = {k: np.concatenate((train[k], later[k])) for k in train}
    directory = TRAIN.parents[1] / "derived" / "noon"
    directory.mkdir(parents=True, exist_ok=True)
    daily, models = replay(data, 90, directory)
    table = summarize("holdout", daily)
    save("holdout.csv", table)
    save("holdout_daily.csv", daily)
    logistic, trees = models
    names = list(features(data, 90))
    gain = trees.booster_.feature_importance(importance_type="gain")
    save("features.csv", [dict(feature=name, standardized_log_odds=coef,
                              split_gain_pct=100 * weight / gain.sum())
                          for name, coef, weight in zip(names, logistic[-1].coef_[0], gain, strict=True)])
    with duckdb.connect() as db:
        db.read_parquet(str(directory / "*.parquet")).create_view("predictions")
        bins = []
        for method in ("logistic", "lightgbm"):
            result = db.sql(f"""
                SELECT least(floor(10 * {method}), 9)::int AS bin,
                       count(*), avg({method}), avg(event::int),
                       sum(({method} - event::int)^2)
                FROM predictions GROUP BY 1 ORDER BY 1
            """)
            for group, n, predicted, observed, squared in result.fetchall():
                bins.append(dict(model=method, lower_bound=group / 10, count=n,
                                 mean_score=predicted, event_rate=observed, squared_error=squared))
        save("calibration.csv", bins)
        example = db.sql("""
            SELECT dt, store_id, product_id, bestsellers, history, logistic, lightgbm,
                   bestsellers_rank, history_rank, logistic_rank, lightgbm_rank, event
            FROM predictions WHERE store_id = 86 AND dt = DATE '2024-06-26'
            ORDER BY lightgbm_rank
        """)
        save("store86.csv", [dict(zip(example.columns, row, strict=True)) for row in example.fetchall()])
    print("Locked selection:", selected)
    for row in table:
        print(row["policy"], row["hits"], "hits out of", row["checks"], "checks")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    verify(TRAIN)
    train = read_days(TRAIN, START, 90)
    if args.evaluate:
        evaluate(train)
    else:
        development(train)


if __name__ == "__main__":
    main()
