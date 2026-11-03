"""Plot Figure 11: Continuous shape-independent load grid validation.

Proves that the saturation knee Theta* is an intrinsic structural transition of
coupled queueing, rather than an artifact of the 5-point campaign load grid.
Four panels:
(a) chain_D2: continuous knee 279.0 req/s vs bracket [234.1, 312.2]
(b) chain_D4: continuous knee 139.4 req/s vs bracket [115.7, 154.2]
(c) chain_D8: continuous knee 69.7 req/s vs bracket [57.5, 76.6]
(d) diamond_D3_W8: continuous knee 76.6 req/s vs bracket [60.0, 80.0]
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

src_dir = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(src_dir))

from dag_topology_builder import build_topology
from des_holding_model import SimParams, simulate_quantiles
from plot_style import (
    FULL_WIDTH_IN, apply_journal_style, SERIES_COLORS, INK_SECONDARY,
    BASELINE_COLOR, SURFACE_COLOR
)
from tail_cascade_analyzer import kneedle_horizon

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PDF_RESULTS = PROJECT_ROOT / "results" / "figures" / "fig11.pdf"
OUT_PDF_PAPER = PROJECT_ROOT / "paper" / "figures" / "fig11.pdf"

CONFIGS = [
    {
        "name": "chain_D2",
        "title": "(a) chain_D2",
        "topo": "chain",
        "args": {"depth": 2},
        "rates": np.linspace(60.0, 320.0, 20),
        "bracket": (234.1, 312.2),
        "expected_knee": 279.0,
    },
    {
        "name": "chain_D4",
        "title": "(b) chain_D4",
        "topo": "chain",
        "args": {"depth": 4},
        "rates": np.linspace(30.0, 160.0, 20),
        "bracket": (115.7, 154.2),
        "expected_knee": 139.4,
    },
    {
        "name": "chain_D8",
        "title": "(c) chain_D8",
        "topo": "chain",
        "args": {"depth": 8},
        "rates": np.linspace(15.0, 80.0, 20),
        "bracket": (57.5, 76.6),
        "expected_knee": 69.7,
    },
    {
        "name": "diamond_D3_W8",
        "title": "(d) diamond_D3_W8",
        "topo": "diamond",
        "args": {"depth": 3, "width": 8},
        "rates": np.linspace(15.0, 80.0, 20),
        "bracket": (60.0, 80.0),
        "expected_knee": 76.6,
    },
]

def main():
    apply_journal_style()
    matplotlib.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]
    fig, axes = plt.subplots(1, 4, figsize=(FULL_WIDTH_IN, 2.3), sharey=False)

    params = SimParams(requests=25_000, warmup_requests=2_500, seed=20261102)

    for idx, (ax, cfg) in enumerate(zip(axes, CONFIGS)):
        graph = build_topology(cfg["topo"], cfg["args"])
        rates = cfg["rates"]
        tails = []
        for r in rates:
            q = simulate_quantiles(graph, r, params, probs=(0.999,))
            tails.append(q[0.999])
        tails = np.array(tails)

        knee_rate, _ = kneedle_horizon(rates, tails)

        ax.plot(rates, tails, "o-", color=SERIES_COLORS[0], markersize=3.5,
                linewidth=1.2, label="Dense DES (P99.9)")

        b_low, b_high = cfg["bracket"]
        ax.axvspan(b_low, b_high, color="#1baf7a", alpha=0.20,
                   label=f"Campaign bracket [{b_low:.0f}, {b_high:.0f}]")

        ax.axvline(knee_rate, color="#eb6834", linestyle="--", linewidth=1.2,
                   label=f"Continuous knee ({knee_rate:.1f})")

        ax.set_title(cfg["title"], fontsize=8, pad=4)
        ax.set_xlabel("Offered rate (req/s)", fontsize=7.5)
        if idx == 0:
            ax.set_ylabel("P99.9 Latency (ms)", fontsize=7.5)
        ax.grid(True, color="#e1e0d9", linestyle="-", linewidth=0.5, alpha=0.7)
        ax.tick_params(labelsize=6.5)

        ax.legend(loc="upper left", fontsize=5.0, frameon=True, facecolor=SURFACE_COLOR, framealpha=0.9)

    fig.tight_layout()
    OUT_PDF_RESULTS.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF_PAPER.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PDF_RESULTS, format="pdf")
    fig.savefig(OUT_PDF_PAPER, format="pdf")
    plt.close(fig)
    print(f"Generated {OUT_PDF_RESULTS} and {OUT_PDF_PAPER}")

if __name__ == "__main__":
    main()
