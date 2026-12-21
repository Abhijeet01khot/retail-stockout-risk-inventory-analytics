"""Compare replay scores. Uses the Phase 6 optional Matplotlib dependency."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

root = Path(__file__).resolve().parents[1] / "reports" / "phase7"
with (root / "scores.csv").open(encoding="utf-8") as file:
    rows = list(csv.DictReader(file))
colors = ["#8598A7", "#00736B", "#37549B"]
labels = ["Recorded average", "Weekday blend", "LightGBM"]
ink, muted = "#112F45", "#456174"
fig, axes = plt.subplots(1, 2, figsize=(11, 5.3), sharey=True)
fig.subplots_adjust(left=0.205, right=0.95, top=0.66, bottom=0.25, wspace=0.16)
fig.text(.045, .923, "STOCKSIGHT    /    DEMAND ESTIMATION", color=muted, size=10, weight="bold")
fig.text(.045, .807, "The best model changed in the final two weeks", color=ink, size=22, weight="bold")
for ax, split, title in zip(axes, ["validation", "test"], ["Validation    29 May – 11 Jun", "Test    12 – 25 Jun"]):
    sample = [r for r in rows if r["split"] == split]
    errors = [float(r["store_day_wape_pct"]) for r in sample]
    ax.barh([2, 1, 0], errors, height=.55, color=colors)
    for y, value in zip([2, 1, 0], errors):
        ax.text(value + 0.6, y, f"{value:.2f}%", color=ink, va="center", size=11,
                weight="bold" if value == min(errors) else "normal")
    ax.set_yticks([2, 1, 0], labels)
    ax.set_xlim(0, 45)
    ax.set_xticks(range(0, 41, 10))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#E5ECF1", linewidth=.8)
    ax.tick_params(length=0, pad=8, labelsize=10, colors=muted)
    ax.set_title(title, loc="left", pad=12, color=ink, size=13, weight="bold")
fig.text(.045, .095, "Store-day WAPE on masked in-stock sales. Lower is better. We selected the weekday blend before scoring the test.", color=ink, size=10.5)
fig.text(.045, .038, "Dingdong FreshRetailNet-50K   /   2024 training split   /   These errors measure observed sales hidden for testing.", color=muted, size=9)
fig.savefig(root / "model-comparison.png", dpi=145, facecolor="white")
