"""Backtest hidden-demand models, then estimate the gap on actual flagged hours."""

import argparse
import csv
from tempfile import TemporaryFile
from datetime import timedelta
from pathlib import Path

import numpy as np

from demand import END, MODELS, START, TEST, VALID, errors, fit, history, masks, predict, read_panel, score
from fetch_train import TRAIN, verify

OUT = Path(__file__).resolve().parents[1] / "reports" / "phase7"


def save(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})


def run(detail=None):
    verify(TRAIN)
    sales, flags, stores, products = read_panel(TRAIN)
    print("Fitting on 34 days of available observations", flush=True)
    model = fit(sales, flags)
    metrics, daily, scenarios, trace, coverage = [], [], [], [], []
    for split, dates in [("validation", range(VALID, TEST)), ("test", range(TEST, END))]:
        totals = {name: np.zeros(5) for name in MODELS}
        for day in dates:
            date = (START + timedelta(days=day)).isoformat()
            stats = history(sales, flags, day)
            hidden, flagged = masks(flags, day)
            pair, hour = np.where(hidden)
            available_days = stats["available_days"]
            if split == "test":
                for label, mask in [("masked", hidden), ("flagged", flagged)]:
                    coverage.append(dict(date=date, sample=label, hours=int(mask.sum()),
                                         sparse_hours=int((mask & (available_days < 7)).sum()),
                                         no_history=int((mask & (available_days == 0)).sum())))
            guesses = predict(model, stats, pair, hour, day)
            actual = sales[day, pair, hour]
            for name, guess in guesses.items():
                result = errors(actual, guess, stores[pair])
                totals[name] += result
                daily.append(dict(date=date, split=split, model=name, **score(result)))

            if split == "validation":
                continue
            pair, hour = np.where(flagged)
            observed = sales[day, pair, hour]
            guesses = predict(model, stats, pair, hour, day)
            support = stats["available_days"][pair, hour]
            if detail is not None:
                from demand_warehouse import write_day
                write_day(detail, date, stores[pair], products[pair], hour + 6, support, guesses)
            full = flagged.all(axis=1)[pair]
            for name, guess in guesses.items():
                for segment, keep in [
                    ("all", np.ones(len(pair), dtype=bool)),
                    ("partial_day", ~full), ("full_window", full),
                    ("sparse_history", support < 7), ("no_history", support == 0),
                ]:
                    seen = observed[keep].sum()
                    estimated = guess[keep].sum()
                    scenarios.append(dict(date=date, model=name, segment=segment,
                                          hours=int(keep.sum()), positive=int((observed[keep] > 0).sum()),
                                          observed=seen, estimated=estimated, net_gap=estimated - seen))
            # Keep a small, auditable example from the Phase 6 investigation.
            for i in np.flatnonzero((stores[pair] == 564) & (products[pair] == 129)):
                trace.append(dict(date=date, hour=int(hour[i] + 6), available_days=int(support[i]),
                                  observed=observed[i], **{k: v[i] for k, v in guesses.items()}))

        scores = {name: score(total) for name, total in totals.items()}
        if split == "validation":
            chosen = min(MODELS, key=lambda name: scores[name]["store_day_wape_pct"])
            print("Frozen validation choice:", chosen, flush=True)
        for name, values in scores.items():
            metrics.append(dict(split=split, model=name, selected=name == chosen, **values))
            print(split, name, values, flush=True)

    summary = []
    for name in MODELS:
        for segment in dict.fromkeys(row["segment"] for row in scenarios):
            rows = [r for r in scenarios if r["model"] == name and r["segment"] == segment]
            sums = {key: sum(r[key] for r in rows)
                    for key in ("hours", "positive", "observed", "estimated", "net_gap")}
            if segment == "all":
                if (sums["hours"] != 2_105_235 or sums["positive"] != 63_226
                        or not np.isclose(sums["observed"], 11006.36, rtol=0, atol=0.001)):
                    raise ValueError("Test stockout totals do not reconcile")
                print(name, sums, flush=True)
            summary.append(dict(model=name, segment=segment, **sums))
    if detail is not None:
        from demand_warehouse import publish
        publish(detail, summary)
    save("coverage", coverage)
    save("scores", metrics)
    save("daily_scores", daily)
    save("scenarios", summary)
    save("daily_gaps", [r for r in scenarios if r["segment"] == "all"])
    save("store564_product129", trace)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warehouse", action="store_true", help="Also load hourly data into StockSight")
    if parser.parse_args().warehouse:
        with TemporaryFile("w+", encoding="ascii", newline="") as file:
            run(file)
    else:
        run()
