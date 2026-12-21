"""Render the seven-day holdout scorecard with Matplotlib."""

import csv
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

root = Path(__file__).resolve().parents[1] / "reports" / "phase8"
with (root / "holdout.csv").open(encoding="utf-8") as file:
    table = {r["policy"]: r for r in csv.DictReader(file)}
with (root / "holdout_daily.csv").open(encoding="utf-8") as file:
    days = list(csv.DictReader(file))

ink, quiet, green, blue = "#112F45", "#486275", "#007369", "#36549B"
fig, (left, right) = plt.subplots(1, 2, figsize=(12, 5.8))
fig.subplots_adjust(left=.145, right=.954, top=.69, bottom=.243, wspace=.32)
fig.text(.043, .925, "STOCKSIGHT    /    NOON INVENTORY CHECKS", color=quiet, size=10, weight="bold")
gap = int(table["lightgbm"]["hits"]) - int(table["history"]["hits"])
fig.text(.043, .816, f"{gap:,} more stockouts identified at the same workload",
         color=ink, size=21, weight="bold")
names = ["lightgbm", "logistic", "history", "bestsellers", "random"]
labels = ["LightGBM", "Logistic", "History", "Bestsellers", "Random*"]
values = [float(table[name]["precision_pct"]) for name in names]
left.set_title("Correct alerts per 100 checks", loc="left", pad=15, fontsize=13, weight="bold", color=ink)
left.barh(range(5), values, color=[green, "#99ADBB", blue, "#99ADBB", "#99ADBB"], height=.58)
left.set_yticks(range(5), labels)
left.invert_yaxis()
left.set_xlim(0, 55)
for i, v in enumerate(values):
    left.text(v + 1, i, f"{v:.2f}", va="center", color=ink, weight="bold", size=10)
right.set_title("Daily precision against the history rule", loc="left", pad=15, fontsize=13, weight="bold", color=ink)
right.set_ylim(20, 61)
right.set_xticks(range(len(days)), [date.fromisoformat(r["date"]).strftime("%d %b") for r in days])
right.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
for key, title, color in [("lightgbm", "LightGBM", green), ("history", "History", blue)]:
    right.plot([100 * int(r[key]) / int(r["checks"]) for r in days],
               marker="o", linewidth=2.4, markersize=5.5, color=color, label=title)
right.legend(frameon=False, loc="lower right", ncol=2, fontsize=9)
for ax, axis in [(left, "x"), (right, "y")]:
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=7, labelsize=9, colors=quiet)
    ax.grid(axis=axis, linewidth=.8, color="#E1EAF0")
fig.text(.043, .094, "31,382 checks per strategy across 898 stores. Each store could select up to five available items per day.", size=10, color=ink)
fig.text(.043, .045, "*Random shows expected hits. Source: Dingdong FreshRetailNet-50K, June 26 through July 2, 2024.", color=quiet, size=9)
fig.savefig(root / "precision.png", dpi=140, facecolor="white")
