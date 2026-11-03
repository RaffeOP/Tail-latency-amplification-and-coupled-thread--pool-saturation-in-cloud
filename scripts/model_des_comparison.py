#!/usr/bin/env python3
"""Measured P99.9 against the closed-form model (M0) and the discrete-event simulation of its assumptions.

For every stable Phase 1 shape-level pair, writes measured, M0, and DES P99.9 (and medians), so the
model error splits into an approximation part (M0 vs DES) and a structural part (DES vs measured).
Output: results/metrics/model_des_comparison.csv.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from analysis_phase1 import MODEL_PARAMS  # noqa: E402
from analytical_dag_model import predict  # noqa: E402
from des_holding_model import HoldingSimulation, SimParams  # noqa: E402
from lqn_style_model import lqn_mean_response_ms  # noqa: E402
import json  # noqa: E402
from model_agreement import METRICS_DIR, shape_graph, stable_level_samples  # noqa: E402

OUT = METRICS_DIR / "model_des_comparison.csv"
FIELDS = ["shape", "rate_rps", "measured_mean_ms", "measured_p50_ms", "measured_p99_ms", "measured_p999_ms",
          "m0_mean_ms", "m0_p999_ms", "lqn_mean_ms", "des_mean_ms", "des_p50_ms", "des_p99_ms", "des_p999_ms"]


def main() -> int:
    with (METRICS_DIR / "phase1_runs.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    first_run = {}
    by_level = defaultdict(list)
    for row in rows:
        first_run.setdefault(row["shape"], row["run_id"])
        by_level[(row["shape"], round(float(row["rate_rps"]), 3))].append(row)
    out_rows = []
    for (shape, rate), samples in sorted(stable_level_samples(rows).items()):
        graph = shape_graph(first_run[shape])
        level_rows = by_level[(shape, rate)]
        means = [json.loads((ROOT / "results/raw_traces/phase1" / r["run_id"] / "meta.json").read_text())["summary"]["mean_us"] / 1e3
                 for r in level_rows]
        m0 = predict(graph, rate, MODEL_PARAMS)
        lqn = lqn_mean_response_ms(graph, rate, MODEL_PARAMS)[0]
        sim = HoldingSimulation(graph, rate, SimParams()).run()
        measured = [np.mean(means)] + [np.mean([float(r[k]) for r in level_rows]) for k in ("p50_ms", "p99_ms")]
        out_rows.append([shape, rate] + [round(float(v), 2) for v in measured] + [round(float(np.mean(samples)), 2),
                         round(m0.root_mean_ms, 2), round(m0.root_quantiles_ms[0.999], 2), round(lqn, 2),
                         round(float(np.mean(sim)), 2)] + [round(float(np.quantile(sim, q)), 2) for q in (0.5, 0.99, 0.999)])
        print(out_rows[-1], flush=True)
    with OUT.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(FIELDS)
        writer.writerows(out_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
