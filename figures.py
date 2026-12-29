"""Rebuild either journal figure from the archived CSVs, without simulation."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

ROOT = Path(__file__).resolve().parent
TEAL, ORANGE, BLUE = "#006d70", "#b14512", "#29496a"
CASES = {
    "base": "Reference", "small": "16 nodes", "large": "64 nodes",
    "dense": "Larger radius", "light": "16 requests", "heavy": "56 requests",
    "clear": "Always idle", "busy": "60% busy", "iid": "Independent slots",
    "sticky": "Persistent activity", "static": "Fixed over the frame",
    "short": "6 slots", "long": "12 slots", "single": "Single channel",
}
STYLE = {
    "pdf.fonttype": 42, "font.size": 10, "font.family": "DejaVu Sans",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.edgecolor": "#7f8a96", "axes.labelcolor": "#132d3d", "text.color": "#132d3d",
    "xtick.color": "#263d4b", "ytick.color": "#263d4b", "axes.axisbelow": True,
}


def plot_admissions(summary):
    """Plot signed mean differences and pointwise paired bootstrap intervals."""
    with summary.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    by_case = {row["case"]: row for row in rows}
    if len(rows) != len(CASES) or by_case.keys() != CASES.keys():
        raise ValueError(f"Expected one summary row for each of the {len(CASES)} scenarios")

    fig, ax = plt.subplots(figsize=(7.1, 6.1))
    y = np.arange(len(CASES))
    left, right = -0.25, 2.2
    for key, name, color, marker, offset in [
        ("frozen", "Against fixed reservations (Frozen)", TEAL, "o", -0.14),
        ("dual", "Against Two orders", ORANGE, "s", 0.14),
    ]:
        data = np.array([[by_case[c][f"{key}_{s}"] for s in ("diff", "lo", "hi")]
                         for c in CASES], dtype=float)
        mean, lo, hi = data.T
        if not np.isfinite(data).all() or (lo > mean).any() or (hi < mean).any():
            raise ValueError(f"Invalid interval for {key}")
        # Never truncate a lower bound to zero. Also allow larger future ranges.
        left = min(left, lo.min() - 0.10)
        right = max(right, hi.max() + 0.10)
        ax.errorbar(mean, y + offset, xerr=[mean - lo, hi - mean], fmt=marker,
                    ms=5, elinewidth=1.5, capsize=3, color=color, label=name, zorder=3)

    ax.set_yticks(y, list(CASES.values()))
    ax.tick_params(axis="y", length=0, pad=8)
    ax.spines["left"].set_visible(True)
    ax.spines["left"].set_color("#7f8a96")
    # A separate dashed reference at zero, behind the intervals and markers.
    ax.axvline(0, color=BLUE, linewidth=1.1, linestyle=(0, (4, 3)), zorder=1)
    ticks = np.arange(0.5, right, 0.5)
    for tick in ticks:
        ax.axvline(tick, color="#e2e7eb", linewidth=0.8, zorder=0)
    ax.set_xticks([left, 0, *ticks], [f"−{abs(left):.2f}", "0", *[f"{v:.1f}" for v in ticks]])
    ax.set_xlim(left, right)
    ax.set_ylim(len(CASES) - 0.45, -0.55)
    ax.set_xlabel("Additional admissions per frame with joint repair", labelpad=9)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.06, 1.005), ncol=2,
              frameon=False, fontsize=9)
    fig.tight_layout()
    return fig


def plot_timing(events):
    """Plot empirical distributions excluding the six-node validation cases."""
    time = defaultdict(list)
    with events.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["case"] != "tiny":
                time[row["policy"]].append(int(row["ns"]) / 1000)
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    for key, name, color, style in [
        ("frozen", "Frozen", BLUE, "-."), ("serial", "New first", "#73548f", ":"),
        ("dual", "Two orders", ORANGE, "--"), ("exact", "Joint repair", TEAL, "-"),
    ]:
        x = np.sort(time[key])
        ax.step(x, (np.arange(len(x)) + 1) / len(x), where="post", label=name,
                color=color, ls=style, lw=1.8)
    ax.set_xscale("log")
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("Computation per request (microseconds, log scale)", labelpad=7)
    ax.set_ylabel("Fraction completed", labelpad=8)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="both", color="#e2e7eb")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    fig.tight_layout()
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", choices=["1", "2", "both"], default="both")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with plt.rc_context(STYLE):
        for number, build, source in [
            ("1", plot_admissions, "summary.csv"), ("2", plot_timing, "events.csv")
        ]:
            if args.figure not in (number, "both"):
                continue
            fig = build(ROOT / source)
            path = args.output_dir / f"Figure_{number}.pdf"
            fig.savefig(path, metadata={"CreationDate": None})
            if number == "1":
                fig.savefig(path.with_suffix(".png"), dpi=300, facecolor="white")
            plt.close(fig)


if __name__ == "__main__":
    main()
