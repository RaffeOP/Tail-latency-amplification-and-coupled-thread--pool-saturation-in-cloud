#!/usr/bin/env python3
"""Amplification at matched root utilization for the Phase 1 shapes.

Gamma_crit in Table 2 is taken at each shape's highest stable level, whose utilization differs by
shape. Here log P99.9 is interpolated linearly in measured root pool utilization between the
replicate-mean points of adjacent load levels, and Gamma_crit is evaluated at rho = 0.5 and 0.7 for
every shape whose levels bracket that utilization. The critical-path median sum is the denominator
of Table 2 (top-level P99.9 divided by the reported Gamma_crit). The additive excess
P99.9 minus the critical-path median sum (ms) is reported beside each factor, because the ratio
falls with depth through its denominator alone.
Output: results/metrics/gamma_matched_utilization.csv.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
METRICS = ROOT / "results" / "metrics"
TARGETS = (0.5, 0.7)
STABLE_RHO = 0.9
MAX_TIMEOUT = 0.01


def main() -> int:
    runs = pd.read_csv(METRICS / "phase1_runs.csv")
    shapes = pd.read_csv(METRICS / "phase1_shapes.csv")
    shapes["shape"] = shapes["shape"].str.replace(" / sync", "", regex=False)
    levels = runs.groupby(["shape", "rate_rps"]).agg(
        rho=("rho_pool_root_measured", "mean"), p999=("p999_ms", "mean"), timeouts=("timeout_fraction", "mean"),
    ).reset_index()
    rows = []
    for shape, part in levels.groupby("shape"):
        part = part.sort_values("rate_rps")
        stable = part[(part.rho < STABLE_RHO) & (part.timeouts <= MAX_TIMEOUT)]
        gamma_top = float(shapes.loc[shapes["shape"] == shape, "gamma_crit_p999"].iloc[0])
        denominator = float(stable.p999.iloc[-1]) / gamma_top
        top_p999 = float(stable.p999.iloc[-1])
        row = {"shape": shape, "critical_path_median_ms": round(denominator, 2),
               "additive_excess_top_ms": round(top_p999 - denominator, 1),
               "rho_top_stable": round(float(stable.rho.iloc[-1]), 3), "gamma_crit_top": gamma_top}
        for target in TARGETS:
            inside = stable.rho.min() <= target <= stable.rho.max()
            value = np.exp(np.interp(target, stable.rho, np.log(stable.p999))) / denominator if inside else np.nan
            row[f"gamma_crit_rho{int(target * 100)}"] = round(float(value), 2)
            row[f"additive_excess_rho{int(target * 100)}_ms"] = round(float((value - 1.0) * denominator), 1)
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(METRICS / "gamma_matched_utilization.csv", index=False)
    print(out.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
