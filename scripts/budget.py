"""Replay store-level inspection caps and price explicit intervention scenarios."""

import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase9"
CAPS = range(11)
POLICIES = ("lightgbm", "history")


def curve(ranks, events):
    """Count each position once, then add positions up to each cap."""
    positions = np.minimum(ranks, len(CAPS))
    counts = np.bincount(positions, minlength=len(CAPS))[:len(CAPS)]
    hits = np.bincount(positions[events], minlength=len(CAPS))[:len(CAPS)]
    return np.column_stack((counts.cumsum(), hits.cumsum()))


def net(checks, hits, success_pct, margin=60, cost=5):
    """Expected contribution less labor, in paise, using whole rupee inputs."""
    return hits * success_pct * margin - 100 * checks * cost


def choose(rows, success_pct, margin=60, cost=5):
    """Select on development only, preferring the smaller cap on a tie."""
    pool = [r for r in rows if r["period"] == "development"]
    return max(pool, key=lambda r: (
        net(r["checks"], r["hits"], success_pct, margin, cost), -r["cap"]
    ))["cap"]


def development():
    from backtest import START
    from fetch_train import TRAIN, verify
    from stockout import fit, predict_day, rank, read_days

    verify(TRAIN)
    data = read_days(TRAIN, START, 90)
    for start in (69, 76, 83):
        print("Replaying development week at day", start, flush=True)
        models = fit(data, start)
        for day in range(start, start + 7):
            rows, scores = predict_day(data, day, models)
            stores = data["store_id"][day, rows]
            products = data["product_id"][day, rows]
            ranks = {p: rank(stores, products, scores[p]) for p in POLICIES}
            yield ranks, data["event"][day, rows]


def holdout():
    import duckdb
    from audit_backtest import verify
    from fetch_eval import EVAL, check_file

    check_file(EVAL)
    with duckdb.connect() as db:
        verify(db)
        data = db.sql("SELECT event, lightgbm_rank, history_rank FROM predictions").fetchnumpy()
    yield {p: data[p + "_rank"] for p in POLICIES}, data["event"]


def replay(period, batches):
    totals = {p: np.zeros((len(CAPS), 2), dtype=np.int64) for p in POLICIES}
    events = 0
    for ranks, labels in batches:
        events += int(labels.sum())
        for policy in POLICIES:
            totals[policy] += curve(ranks[policy], labels)
    if not np.array_equal(totals["history"][:, 0], totals["lightgbm"][:, 0]):
        raise ValueError("Check budgets disagree")
    with (ROOT / "reports" / "phase8" / f"{period}.csv").open() as file:
        expected = {r["policy"]: r for r in csv.DictReader(file)
                    if r["period"] in ("pooled", "holdout")}
    for policy, values in totals.items():
        old = expected[policy]
        if (*values[5], events) != tuple(int(old[k]) for k in ("checks", "hits", "events")):
            raise ValueError(f"Five-check result changed for {period} {policy}")
        for cap, (checks, hits) in enumerate(values):
            yield dict(period=period, policy=policy, cap=cap, checks=int(checks),
                       hits=int(hits), events=events)


def scenarios(records):
    for policy in POLICIES:
        rows = [r for r in records if r["policy"] == policy]
        later = {r["cap"]: r for r in rows if r["period"] == "holdout"}
        for success in (10, 20, 30):
            cap = choose(rows, success)
            for k, row in later.items():
                extra_checks = row["checks"] - later[5]["checks"]
                extra_hits = row["hits"] - later[5]["hits"]
                added = row["checks"] - later[max(k - 1, 0)]["checks"]
                found = row["hits"] - later[max(k - 1, 0)]["hits"]
                yield dict(policy=policy, success_pct=success, cap=k, selected=k == cap,
                           hours=round(row["checks"] * 2 / 60, 2),
                           net_inr=net(row["checks"], row["hits"], success) // 100,
                           checks_vs_5=extra_checks, hits_vs_5=extra_hits,
                           net_vs_5_inr=net(extra_checks, extra_hits, success) // 100,
                           marginal_checks=added, marginal_hits=found,
                           marginal_break_even_pct=round(100 * added * 5 / (found * 60), 2)
                           if found else None)


def save(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    records = list(replay("development", development()))
    records.extend(replay("holdout", holdout()))
    priced = list(scenarios(records))
    OUT.mkdir(parents=True, exist_ok=True)
    save("capacity.csv", records)
    save("scenarios.csv", priced)
    demo = ROOT / "demo"
    demo.mkdir(exist_ok=True)
    payload = json.dumps(records, indent=2)
    (demo / "capacity.js").write_text(f"const capacity = {payload};\n", encoding="utf-8")
    for row in priced:
        if row["selected"]:
            print(row)


if __name__ == "__main__":
    main()
