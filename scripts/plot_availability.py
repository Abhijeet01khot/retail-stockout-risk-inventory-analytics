"""Render the hourly comparison from the verified export. Requires matplotlib."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

folder = Path(__file__).resolve().parents[1] / "reports" / "phase6"
with (folder / "hourly.csv").open(encoding="utf-8") as file:
    data = list(csv.DictReader(file))

ink, quiet, accent = "#112F45", "#456174", "#AD4611"
fig, axes = plt.subplots(2, 1, figsize=(11, 7.6), sharex=True)
fig.subplots_adjust(left=0.087, right=0.958, bottom=0.16, top=0.79, hspace=0.54)
fig.text(0.045, 0.947, "STOCKSIGHT    /    AVAILABILITY", color=quiet, size=10, weight="bold")
fig.text(0.045, 0.882, "When do new stockouts peak?", color=ink, size=24, weight="bold")
for ax, column, label, color, top in [
    (axes[0], "transition_pct", "New flags among items available one hour earlier", accent, 8),
    (axes[1], "stockout_pct", "All flagged items as a share of items observed", ink, 50),
]:
    points = [(int(r["hour_of_day"]), float(r[column])) for r in data if r[column]]
    hours, rates = zip(*points)
    peak, rate = max(points, key=lambda point: point[1])
    ax.bar(hours, rates, width=0.72, color=[color if h == peak else "#ACC5D3" for h in hours])
    ax.set(xlim=(5.45, 21.55), ylim=(0, top))
    ax.set_title(label, loc="left", pad=15, color=ink, fontsize=13, weight="bold")
    ax.annotate(f"{rate:.2f}%", (peak, rate), xytext=(0, 5), textcoords="offset points",
                ha="center", color=color, fontsize=11, weight="bold")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#E5ECF1", linewidth=0.8)
    ax.spines[:].set_visible(False)
    ax.set_yticks(range(0, top + 1, top // 4 if top == 8 else 10))
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.tick_params(length=0, pad=7, labelbottom=True, labelsize=9, colors=quiet)
    ax.set_xticks(range(6, 22), [f"{h:02}:00" for h in range(6, 22)])
axes[0].text(6, 0.24, "n/a", ha="center", fontsize=9, color=quiet)
fig.text(0.045, 0.063, "Each hour marks the start of a 60-minute interval. The 06:00 interval has no earlier observation in the window.", color=quiet, size=10)
fig.text(0.045, 0.028, "Source: Dingdong FreshRetailNet-50K  /  Training split  /  28 March to 25 June 2024", color=quiet, size=9)
fig.savefig(folder / "hourly.png", dpi=155, facecolor="white")
