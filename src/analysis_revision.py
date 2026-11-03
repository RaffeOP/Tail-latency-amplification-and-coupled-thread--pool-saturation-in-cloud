"""Analysis of the revision campaign (Phases 8 to 11) under the rules of results/revision2/plan.json.

Phase 8, 9  per sweep: level summaries, last stable level, Theta* by the unchanged curvature estimator
            with a 1000-resample two-stage bootstrap percentile interval, CPU at the last stable level
            (host share and the busiest vertex), and model predictions at the stable levels.
Phase 10    per cell: goodput within the SLA, success fraction, P99.9 of successful requests, and P99.9
            with failures counted at the SLA, each as a replicate mean with a bootstrap interval.
Phase 11    within-block differences of traced runs against their own block's baseline.
Writes CSVs to results/metrics/ (revision_*.csv). Tables are built by scripts/make_revision2_tables.py.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from analysis_phase1 import MODEL_PARAMS
from analytical_dag_model import predict
from dag_topology_builder import build_topology
from moment_model import root_quantile_ms
from result_loader import RunData, load_runs
from tail_cascade_analyzer import (
    BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED,
    kneedle_horizon,
    replicate_tail_ms,
    resampled_level_tail,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW = PROJECT_ROOT / "results" / "raw_traces"
METRICS = PROJECT_ROOT / "results" / "metrics"
STABLE_RHO = 0.9
MAX_TIMEOUT = 0.01
HOST_CORES = 8
MIN_LEVELS = 4
CI_LOW, CI_HIGH = 2.5, 97.5
NS_PER_S = 1e9
SWEEP_ID = re.compile(r"^p(\d+)-(?P<key>.+)-G(?P<level>\d+)-r(?P<rep>\d+)$")


def vertex_cores(run: RunData) -> Dict[int, float]:
    rows = run.telemetry_rows
    span_s = (rows[-1]["t_ns"] - rows[0]["t_ns"]) / NS_PER_S
    cores = {}
    for key in rows[0]:
        if key.startswith("vertex_cpu_s_"):
            cores[int(key.rsplit("_", 1)[1])] = (rows[-1][key] - rows[0][key]) / span_s
    return cores


def level_summary(runs: List[RunData]) -> Dict[str, float]:
    busiest = [max(vertex_cores(run).values(), default=float("nan")) for run in runs]
    return {
        "rate_rps": runs[0].rate_rps,
        "replicates": len(runs),
        "rho_root": float(np.nanmean([run.measured_root_pool_utilization() for run in runs])),
        "timeout_fraction": float(np.mean([run.timeout_fraction() for run in runs])),
        "p50_ms": float(np.mean([run.percentile_ms("p50") for run in runs])),
        "p99_ms": float(np.mean([run.percentile_ms("p99") for run in runs])),
        "p999_ms": float(np.mean([run.percentile_ms("p999") for run in runs])),
        "node_cores": float(np.mean([run.node_cores() for run in runs])),
        "busiest_vertex_cores": float(np.mean(busiest)),
        "background_cores": float(np.mean([run.background_cores() for run in runs])),
    }


def sweep_groups(phase: int) -> Dict[str, Dict[int, List[RunData]]]:
    groups: Dict[str, Dict[int, List[RunData]]] = defaultdict(lambda: defaultdict(list))
    for run in load_runs(RAW / f"phase{phase}"):
        match = SWEEP_ID.match(run.run_id)
        groups[match.group("key")][int(match.group("level"))].append(run)
    return groups


def horizon_interval(rates: np.ndarray, replicate_samples: List[List[np.ndarray]]) -> Tuple[float, float, float]:
    """Theta* with a 95% percentile interval from the two-stage bootstrap of Section III."""
    point_tails = np.array([np.mean([replicate_tail_ms(s) for s in reps]) for reps in replicate_samples])
    point, _ = kneedle_horizon(rates, point_tails)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        tails = np.array([resampled_level_tail(reps, rng) for reps in replicate_samples])
        draws.append(kneedle_horizon(rates, tails)[0])
    return point, float(np.percentile(draws, CI_LOW)), float(np.percentile(draws, CI_HIGH))


def model_columns(run: RunData, rate: float) -> Dict[str, float]:
    graph = build_topology(str(run.run["topology"]), dict(run.run["topology_args"]))
    return {
        "m0_p999_ms": predict(graph, rate, MODEL_PARAMS).root_quantiles_ms[0.999],
        "m2_p999_ms": root_quantile_ms(graph, rate, MODEL_PARAMS, 0.999)[0],
    }


def analyze_sweeps(phase: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    level_rows, sweep_rows = [], []
    for key, levels in sorted(sweep_groups(phase).items()):
        ordered = [levels[level] for level in sorted(levels)]
        summaries = [dict(level_summary(runs), sweep=key, level=level) for level, runs in zip(sorted(levels), ordered)]
        for summary, runs in zip(summaries, ordered):
            summary["stable"] = summary["rho_root"] < STABLE_RHO and summary["timeout_fraction"] <= MAX_TIMEOUT
            if summary["stable"]:
                summary.update(model_columns(runs[0], summary["rate_rps"]))
        level_rows.extend(summaries)
        sweep_rows.append(sweep_summary(key, summaries, ordered))
    return pd.DataFrame(level_rows), pd.DataFrame(sweep_rows)


def sweep_summary(key: str, summaries: List[dict], ordered: List[List[RunData]]) -> dict:
    stable = [s for s in summaries if s["stable"]]
    last = stable[-1] if stable else summaries[0]
    row = {"sweep": key, "levels": len(summaries), "last_stable_rps": last["rate_rps"] if stable else float("nan"),
           "rho_root_last_stable": last["rho_root"], "host_cpu_share_last_stable": last["node_cores"] / HOST_CORES,
           "node_cores_last_stable": last["node_cores"], "busiest_vertex_cores_last_stable": last["busiest_vertex_cores"],
           "first_unstable_rps": next((s["rate_rps"] for s in summaries if not s["stable"]), float("nan"))}
    if len(summaries) >= MIN_LEVELS:
        rates = np.array([s["rate_rps"] for s in summaries])
        samples = [[run.measured_latency_ms() for run in runs] for runs in ordered]
        row["theta_star_rps"], row["theta_ci_low_rps"], row["theta_ci_high_rps"] = horizon_interval(rates, samples)
    return row


def penalized_p999_ms(run: RunData) -> float:
    """P99.9 over all measured requests, with every failure counted at the SLA bound."""
    measured = run.measured
    latency_ms = run.latency_us[measured] / 1000.0
    failed = run.outcome[measured] != 0
    sla_ms = float(run.run["sla_ms"])
    return float(np.percentile(np.where(failed, np.maximum(latency_ms, sla_ms), latency_ms), 99.9))


def bootstrap_mean_interval(values: List[float], seed: int = BOOTSTRAP_SEED) -> Tuple[float, float]:
    data = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = [rng.choice(data, size=data.size, replace=True).mean() for _ in range(BOOTSTRAP_RESAMPLES)]
    return float(np.percentile(means, CI_LOW)), float(np.percentile(means, CI_HIGH))


def controller_cell(run_id: str) -> str:
    return run_id.rsplit("-r", 1)[0]


def analyze_controllers() -> pd.DataFrame:
    from analysis_phases35 import goodput_for_run
    cells: Dict[str, List[RunData]] = defaultdict(list)
    for run in load_runs(RAW / "phase10"):
        cells[controller_cell(run.run_id)].append(run)
    rows = []
    for cell, runs in sorted(cells.items()):
        metrics = np.array([goodput_for_run(run) for run in runs])
        penalized = [penalized_p999_ms(run) for run in runs]
        row = {"cell": cell, "controller": str(runs[0].run["controller"]), "fault": str(runs[0].run["fault"]),
               "fault_target": int(runs[0].run["fault_target"]), "shape": runs[0].run["shape"],
               "rate_rps": runs[0].rate_rps, "replicates": len(runs), "params": str(runs[0].run.get("extra", {})),
               "sla_ms": float(runs[0].run["sla_ms"])}
        for index, name in enumerate(("goodput_rps", "success_fraction", "p999_ok_ms")):
            row[name] = float(np.nanmean(metrics[:, index]))
            row[f"{name}_ci_low"], row[f"{name}_ci_high"] = bootstrap_mean_interval(metrics[:, index])
        row["p999_penalized_ms"] = float(np.mean(penalized))
        row["sla_compliance"] = row["goodput_rps"] / row["rate_rps"]
        row["late_completion"] = row["success_fraction"] - row["sla_compliance"]
        rows.append(row)
    return pd.DataFrame(rows)


def analyze_tracing() -> pd.DataFrame:
    pattern = re.compile(r"^p11-(?P<load>\w+)-b(?P<block>\d+)-(?P<exporter>\w+)-rate(?P<rate>\d+)$")
    rows = []
    for run in load_runs(RAW / "phase11"):
        match = pattern.match(run.run_id)
        rows.append({"load": match.group("load"), "block": int(match.group("block")),
                     "exporter": match.group("exporter"), "rate_percent": int(match.group("rate")),
                     "rate_rps": run.rate_rps, "p99_ms": run.percentile_ms("p99"), "p999_ms": run.percentile_ms("p999"),
                     "background_cores": run.background_cores()})
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    base = frame[frame.rate_percent == 0].set_index(["load", "block"])
    traced = frame[frame.rate_percent > 0].copy()
    for metric in ("p99_ms", "p999_ms", "background_cores"):
        traced[f"delta_{metric}"] = [row[metric] - base.loc[(row["load"], row["block"]), metric]
                                     for _, row in traced.iterrows()]
    return traced


def main(argv: List[str]) -> int:
    phases = [int(arg) for arg in argv] or [8, 9, 10, 11]
    for phase in phases:
        if not (RAW / f"phase{phase}" / "manifest.jsonl").exists():
            print(f"phase {phase}: no accepted runs yet")
            continue
        if phase in (8, 9):
            levels, sweeps = analyze_sweeps(phase)
            levels.to_csv(METRICS / f"revision_phase{phase}_levels.csv", index=False)
            sweeps.to_csv(METRICS / f"revision_phase{phase}_sweeps.csv", index=False)
        elif phase == 10:
            analyze_controllers().to_csv(METRICS / "revision_phase10_cells.csv", index=False)
        elif phase == 11:
            analyze_tracing().to_csv(METRICS / "revision_phase11_blocks.csv", index=False)
        print(f"phase {phase}: written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
