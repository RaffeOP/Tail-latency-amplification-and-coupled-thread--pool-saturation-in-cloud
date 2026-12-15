"""Plot Figure 10: Discrete-event simulation benchmark of nine overload controllers.

Panels:
(a) Goodput meeting SLA (req/s) under hang fault at high load (154.2 req/s)
(b) Late completion fraction (%) under hang fault, showing wasted capacity in baselines
(c) P99.9 latency of successful requests (ms) under hang fault
"""

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

src_dir = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(src_dir))

from plot_style import (
    FULL_WIDTH_IN, apply_journal_style, SERIES_COLORS, INK_SECONDARY,
    BASELINE_COLOR, SURFACE_COLOR
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = PROJECT_ROOT / "results" / "metrics" / "controller_comparison_benchmark.csv"
OUT_PDF_RESULTS = PROJECT_ROOT / "results" / "figures" / "fig10.pdf"
OUT_PDF_PAPER = PROJECT_ROOT / "paper" / "figures" / "fig10.pdf"

CONTROLLER_LABELS = {
    "static_cb": "Static CB",
    "naive_retry": "Naive Retry",
    "retry_budget": "Retry Budget",
    "dagor": "DAGOR",
    "breakwater": "Breakwater",
    "gradient_only": "Gradient Only",
    "deadline_only": "Deadline Only",
    "dacshed": "DAC-Shed",
    "dacshed_retry": "DAC-Shed+Retry",
}

CONTROLLER_ORDER = [
    "static_cb",
    "naive_retry",
    "retry_budget",
    "dagor",
    "breakwater",
    "gradient_only",
    "deadline_only",
    "dacshed",
    "dacshed_retry",
]

CONTROLLER_COLORS = [
    "#898781",  # Static CB (neutral gray)
    "#eb6834",  # Naive Retry (coral red)
    "#eda100",  # Retry Budget (amber)
    "#d9534f",  # DAGOR (brick red)
    "#9b59b6",  # Breakwater (purple)
    "#5dade2",  # Gradient Only (light blue)
    "#1baf7a",  # Deadline Only (green)
    "#2a78d6",  # DAC-Shed (primary blue)
    "#16a085",  # DAC-Shed+Retry (dark teal)
]

def load_data():
    with open(METRICS_PATH, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    hang_rows = {
        r["controller"]: r for r in rows
        if r["fault"] == "hang" and float(r["rate_rps"]) == 154.2
    }
    return hang_rows

def main():
    apply_journal_style()
    data = load_data()

    names = [CONTROLLER_LABELS[c] for c in CONTROLLER_ORDER]
    goodput = [float(data[c]["goodput_rps"]) for c in CONTROLLER_ORDER]
    goodput_ci = [float(data[c].get("goodput_ci95", 0.0)) for c in CONTROLLER_ORDER]
    late_pct = [float(data[c]["late_frac"]) * 100.0 for c in CONTROLLER_ORDER]
    late_ci = [float(data[c].get("late_ci95", 0.0)) * 100.0 for c in CONTROLLER_ORDER]
    p999_ok = [float(data[c]["p999_ok_ms"]) for c in CONTROLLER_ORDER]
    p999_ci = [float(data[c].get("p999_ok_ci95", 0.0)) for c in CONTROLLER_ORDER]

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(FULL_WIDTH_IN, 2.5))
    y_pos = np.arange(len(CONTROLLER_ORDER))
    err_kw = {"elinewidth": 0.7, "capsize": 1.5, "ecolor": "#333333"}

    # Panel (a): Goodput meeting SLA
    bars1 = ax1.barh(y_pos, goodput, xerr=goodput_ci, error_kw=err_kw, color=CONTROLLER_COLORS, height=0.68, edgecolor="none")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=7)
    ax1.invert_yaxis()
    ax1.set_xlabel("Goodput within SLA (req/s)", fontsize=7.5)
    ax1.set_title("(a) Goodput within SLA", fontsize=8, pad=4)
    ax1.grid(axis="x", color="#e1e0d9", linestyle="-", linewidth=0.5, alpha=0.7)
    ax1.set_xlim(0, 118)
    for bar, ci in zip(bars1, goodput_ci):
        w = bar.get_width()
        ax1.text(w + ci + 1.5, bar.get_y() + bar.get_height() / 2, f"{w:.1f}",
                 va="center", ha="left", fontsize=6.5, color=INK_SECONDARY)

    # Panel (b): Late completion percentage
    bars2 = ax2.barh(y_pos, late_pct, xerr=late_ci, error_kw=err_kw, color=CONTROLLER_COLORS, height=0.68, edgecolor="none")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([])
    ax2.invert_yaxis()
    ax2.set_xlabel("Late Completions (%)", fontsize=7.5)
    ax2.set_title("(b) Wasted Capacity", fontsize=8, pad=4)
    ax2.grid(axis="x", color="#e1e0d9", linestyle="-", linewidth=0.5, alpha=0.7)
    ax2.set_xlim(0, 108)
    for bar, ci in zip(bars2, late_ci):
        w = bar.get_width()
        ax2.text(w + ci + 1.5, bar.get_y() + bar.get_height() / 2, f"{w:.1f}%",
                 va="center", ha="left", fontsize=6.5, color=INK_SECONDARY)

    # Panel (c): P99.9 latency of OK requests
    bars3 = ax3.barh(y_pos, p999_ok, xerr=p999_ci, error_kw=err_kw, color=CONTROLLER_COLORS, height=0.68, edgecolor="none")
    ax3.set_yticks(y_pos)
    ax3.set_yticklabels([])
    ax3.invert_yaxis()
    ax3.set_xlabel("P99.9 OK Latency (ms)", fontsize=7.5)
    ax3.set_title("(c) Tail Latency of OK", fontsize=8, pad=4)
    ax3.grid(axis="x", color="#e1e0d9", linestyle="-", linewidth=0.5, alpha=0.7)
    ax3.set_xlim(0, 11500)
    ax3.axvline(250.0, color="#d9534f", linestyle="--", linewidth=0.8, alpha=0.8, label="250ms SLA")
    ax3.legend(loc="lower right", fontsize=6.5, frameon=False)
    for bar, ci in zip(bars3, p999_ci):
        w = bar.get_width()
        ax3.text(w + ci + 200.0, bar.get_y() + bar.get_height() / 2, f"{w:.0f}",
                 va="center", ha="left", fontsize=6.5, color=INK_SECONDARY)

    fig.subplots_adjust(left=0.15, right=0.98, top=0.88, bottom=0.18, wspace=0.22)
    OUT_PDF_RESULTS.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF_PAPER.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PDF_RESULTS, format="pdf")
    fig.savefig(OUT_PDF_PAPER, format="pdf")
    plt.close(fig)
    print(f"Generated {OUT_PDF_RESULTS} and {OUT_PDF_PAPER}")

if __name__ == "__main__":
    main()
