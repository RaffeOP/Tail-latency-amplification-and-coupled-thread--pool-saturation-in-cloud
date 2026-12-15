"""Plot Figure 11 (Fig. 8 in manuscript): Full-span capacity knee validation.

Overlays full-range continuous DES curves (spanning 0.15 to ~1.05 of pool capacity),
physical hardware mini-sweeps reaching rho_root >= 0.90 (physical_knee_sweep_v2.csv),
and the coarse 5-point Phase 1 onset bracket [L3, L4].
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

src_dir = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(src_dir))

from dag_topology_builder import build_topology
from des_holding_model import SimParams, simulate_quantiles
from plot_style import (
    FULL_WIDTH_IN, apply_journal_style, SERIES_COLORS, SURFACE_COLOR
)
from tail_cascade_analyzer import kneedle_horizon

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PDF_RESULTS = PROJECT_ROOT / "results" / "figures" / "fig11.pdf"
OUT_PDF_PAPER = PROJECT_ROOT / "paper" / "figures" / "fig11.pdf"
HW_KNEE_CSV = PROJECT_ROOT / "results" / "track_b" / "physical_knee_sweep_v2.csv"

CONFIGS = [
    {
        "name": "chain_D2",
        "title": "(a) chain_D2 (cap 390.2)",
        "topo": "chain",
        "args": {"depth": 2},
        "rates": np.linspace(60.0, 390.0, 24),
        "bracket": (234.1, 312.2),
    },
    {
        "name": "chain_D4",
        "title": "(b) chain_D4 (cap 192.8)",
        "topo": "chain",
        "args": {"depth": 4},
        "rates": np.linspace(30.0, 193.0, 24),
        "bracket": (115.7, 154.2),
    },
    {
        "name": "chain_D8",
        "title": "(c) chain_D8 (cap 95.8)",
        "topo": "chain",
        "args": {"depth": 8},
        "rates": np.linspace(15.0, 96.0, 24),
        "bracket": (57.5, 76.6),
    },
    {
        "name": "diamond_D3_W8",
        "title": "(d) diamond_D3_W8 (cap 100.0)",
        "topo": "diamond",
        "args": {"depth": 3, "width": 8},
        "rates": np.linspace(15.0, 100.0, 24),
        "bracket": (60.0, 80.0),
    },
]


def main():
    apply_journal_style()
    matplotlib.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]
    fig, axes = plt.subplots(1, 4, figsize=(FULL_WIDTH_IN, 2.55), sharey=False)

    params = SimParams(requests=25_000, warmup_requests=2_500, seed=20261102)
    hw_df = pd.read_csv(HW_KNEE_CSV)

    for idx, (ax, cfg) in enumerate(zip(axes, CONFIGS)):
        graph = build_topology(cfg["topo"], cfg["args"])
        rates = cfg["rates"]
        tails = np.array([simulate_quantiles(graph, r, params, probs=(0.999,))[0.999] for r in rates])
        des_knee, _ = kneedle_horizon(rates, tails)

        hw_sub = hw_df[hw_df["shape"] == cfg["name"]].sort_values("rate_rps")
        hw_r = hw_sub["rate_rps"].to_numpy()
        hw_p = hw_sub["p999_ms"].to_numpy()
        hw_rho = hw_sub["root_pool_util"].to_numpy()
        hw_knee, _ = kneedle_horizon(hw_r, hw_p)
        hw_knee_rho = float(np.interp(hw_knee, hw_r, hw_rho))

        ax.plot(rates, tails, "-", color=SERIES_COLORS[0], linewidth=1.3, label=f"DES (knee {des_knee:.1f})")
        ax.plot(hw_r, hw_p, "s-", color="#222222", markersize=3.0, linewidth=1.0,
                label=f"Hardware (knee {hw_knee:.0f}, ρ={hw_knee_rho:.2f})")

        b_low, b_high = cfg["bracket"]
        ax.axvspan(b_low, b_high, color="#1baf7a", alpha=0.18,
                   label=f"P1 bracket [{b_low:.0f}, {b_high:.0f}]")
        ax.axvline(des_knee, color="#eb6834", linestyle="--", linewidth=1.1)
        ax.axvline(hw_knee, color="#222222", linestyle=":", linewidth=1.1)

        ax.set_yscale("log")
        ax.set_title(cfg["title"], fontsize=7.0, pad=4)
        ax.set_xlabel("Offered rate (req/s)", fontsize=7.5)
        if idx == 0:
            ax.set_ylabel("P99.9 Latency (ms)", fontsize=7.5)
        ax.grid(True, color="#e1e0d9", linestyle="-", linewidth=0.5, alpha=0.7)
        ax.tick_params(labelsize=6.5)
        ax.legend(loc="upper left", fontsize=4.5, frameon=True, facecolor=SURFACE_COLOR, framealpha=0.92)

    fig.subplots_adjust(left=0.105, right=0.985, top=0.87, bottom=0.19, wspace=0.30)
    OUT_PDF_RESULTS.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF_PAPER.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PDF_RESULTS, format="pdf", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(OUT_PDF_PAPER, format="pdf", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print(f"Generated {OUT_PDF_RESULTS} and {OUT_PDF_PAPER}")


if __name__ == "__main__":
    main()
