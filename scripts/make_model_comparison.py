#!/usr/bin/env python3
"""Table and figure comparing M0, M2, the LQN-style solution and the DES with the measurements.

Reads results/metrics/model_des_comparison.csv, adds the M2 predictions, and writes
results/metrics/model_comparison.csv, tables/tab15_model_comparison.tex and results/figures/fig09.pdf.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import NullFormatter  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from analysis_phase1 import MODEL_PARAMS  # noqa: E402
from model_agreement import shape_graph  # noqa: E402
from moment_model import root_quantile_ms  # noqa: E402
from plot_style import COLUMN_WIDTH_IN, FULL_WIDTH_IN, SAVE_DPI, SERIES_COLORS, SERIES_MARKERS, apply_journal_style  # noqa: E402

METRICS = ROOT / "results" / "metrics"
WITHIN_BAND = 1.25
FAMILY_ORDER = ("chain", "sg", "diamond", "deathstar")
FAMILY_LABEL = {"chain": "Chain", "sg": "Scatter-gather", "diamond": "Diamond in-cast", "deathstar": "DeathStar"}


def add_m2(frame: pd.DataFrame) -> pd.DataFrame:
    with (METRICS / "phase1_runs.csv").open(newline="") as handle:
        first = {}
        for row in csv.DictReader(handle):
            first.setdefault(row["shape"], row["run_id"])
    m2_mean, m2_p999 = [], []
    for _, row in frame.iterrows():
        quantile, moments = root_quantile_ms(shape_graph(first[row["shape"]]), row["rate_rps"], MODEL_PARAMS, 0.999)
        m2_mean.append(moments.mean)
        m2_p999.append(quantile)
    frame = frame.assign(m2_mean_ms=np.round(m2_mean, 2), m2_p999_ms=np.round(m2_p999, 2))
    return frame.assign(family=frame["shape"].str.split("_").str[0])


def summary(ratios: pd.Series) -> tuple:
    return (np.median(ratios), 100.0 * np.median(np.abs(ratios - 1.0)),
            100.0 * np.mean(np.abs(np.log(ratios)) < np.log(WITHIN_BAND)))


def rank_correlation(frame: pd.DataFrame, measured: str, predicted: str) -> float:
    return float(spearmanr(frame[measured], frame[predicted]).statistic)


def table_rows(frame: pd.DataFrame) -> list:
    specs = [
        ("Mean", "M0 (max of means)", "measured_mean_ms", "m0_mean_ms"),
        ("Mean", "LQN-style (Erlang-C layers)", "measured_mean_ms", "lqn_mean_ms"),
        ("Mean", "M2 (moment propagation)", "measured_mean_ms", "m2_mean_ms"),
        ("Mean", "DES of model assumptions", "measured_mean_ms", "des_mean_ms"),
        ("P99.9", "M0 (max of means)", "measured_p999_ms", "m0_p999_ms"),
        ("P99.9", "M2 (moment propagation)", "measured_p999_ms", "m2_p999_ms"),
        ("P99.9", "DES of model assumptions", "measured_p999_ms", "des_p999_ms"),
    ]
    rows = []
    for metric, name, measured, predicted in specs:
        ratios = frame[measured] / frame[predicted]
        families = [np.median(ratios[frame.family == fam]) for fam in FAMILY_ORDER]
        med, mdape, within = summary(ratios)
        rho = rank_correlation(frame, measured, predicted)
        rows.append(f"{metric} & {name} & " + " & ".join(f"{v:.2f}" for v in families)
                    + f" & {med:.2f} & {mdape:.1f} & {within:.0f} & {rho:.2f} \\\\")
    return rows


def write_table(frame: pd.DataFrame) -> None:
    lines = [
        r"\begin{table}[t]", r"\centering", r"\footnotesize",
        r"\caption{Model agreement on the 60 stable Phase~1 shape-level pairs. Family columns give the median "
        r"ratio of measured to predicted values (below one means over-prediction). MdAPE is the median absolute "
        r"percentage error of the ratio, and the last column is the share of pairs within a factor of 1.25. "
        r"$r_s$ is the Spearman rank correlation between measured and predicted values. The LQN-style solution gives means only. M2 was formulated after these data were analysed and is evaluated in-sample across the 60 stable pairs.}",
        r"\label{tab:model_comparison}", r"\resizebox{\linewidth}{!}{%", r"\begin{tabular}{@{}llrrrrrrrr@{}}", r"\toprule",
        r"Metric & Model & Chain & SG & Diamond & DeathStar & All & MdAPE (\%) & Within 1.25 (\%) & $r_s$ \\", r"\midrule",
    ]
    rows = table_rows(frame)
    lines += rows[:4] + [r"\midrule"] + rows[4:]
    lines += [r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table}"]
    (ROOT / "tables" / "tab15_model_comparison.tex").write_text("\n".join(lines) + "\n")


def write_figure(frame: pd.DataFrame) -> None:
    apply_journal_style()
    fig, axes = plt.subplots(1, 3, figsize=(FULL_WIDTH_IN, COLUMN_WIDTH_IN * 0.78), sharex=True, sharey=True)
    panels = (("M0 (closed form)", "m0_p999_ms"), ("M2 (moment propagation)", "m2_p999_ms"),
              ("DES of model assumptions", "des_p999_ms"))
    lo, hi = 40.0, 1000.0
    for ax, (title, column) in zip(axes, panels):
        ax.fill_between([lo, hi], [lo / WITHIN_BAND, hi / WITHIN_BAND], [lo * WITHIN_BAND, hi * WITHIN_BAND],
                        color="#e1e0d9", alpha=0.6, linewidth=0)
        ax.plot([lo, hi], [lo, hi], color="#898781", linewidth=0.8, linestyle="--")
        for index, family in enumerate(FAMILY_ORDER):
            part = frame[frame.family == family]
            ax.scatter(part[column], part["measured_p999_ms"], s=14, marker=SERIES_MARKERS[index],
                       color=SERIES_COLORS[index], label=FAMILY_LABEL[family], linewidths=0)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ticks = [50, 100, 200, 500, 1000]
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_xticks(ticks, [str(t) for t in ticks])
        ax.set_yticks(ticks, [str(t) for t in ticks])
        ax.set_title(title)
        ax.set_xlabel("Predicted P99.9 (ms)")
    axes[0].set_ylabel("Measured P99.9 (ms)")
    axes[0].legend(loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig(ROOT / "results" / "figures" / "fig09.pdf", dpi=SAVE_DPI)


def main() -> int:
    frame = add_m2(pd.read_csv(METRICS / "model_des_comparison.csv"))
    frame.to_csv(METRICS / "model_comparison.csv", index=False)
    write_table(frame)
    write_figure(frame)
    return 0


if __name__ == "__main__":
    sys.exit(main())
