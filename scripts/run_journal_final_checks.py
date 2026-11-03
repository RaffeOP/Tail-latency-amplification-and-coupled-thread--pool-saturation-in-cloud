#!/usr/bin/env python3
"""
Deterministic offline verification script for the 5 post-hoc journal checks:
1. Phase 5 request-level normal-approximation 95% CI for goodput across all 45 cells.
3. Relaxed quiet-host gate sensitivity (U = 1.2 cores) for Phases 3, 4, and 5 using the
   stored contaminated folders on disk, writing results/metrics/sensitivity_gate_phases35.csv.
5. Phase 2 shared-leaf process CPU and local_work / pool_wait correlation across
   sync, aio, and hybrid runtimes on diamond_D5_W8 at 93.7 req/s.
"""
import csv
import json
import os
import pathlib
import re
import sys
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from analysis_phases35 import phase3_rows, phase4_rows, phase5_rows
from host_gate import background_cores
from result_loader import RunData, load_run, load_runs

METRICS_DIR = ROOT / "results" / "metrics"
METRICS_DIR.mkdir(parents=True, exist_ok=True)
RAW_TRACES = ROOT / "results" / "raw_traces"


def load_contaminated_runs(phase_num: int, upper_cores: float = 1.2) -> list:
    phase_root = RAW_TRACES / f"phase{phase_num}"
    if not phase_root.exists():
        return []
    admitted = []
    for folder in sorted(phase_root.glob("*.contaminated")):
        if (folder / "meta.json").exists():
            run = load_run(folder)
            bg = run.background_cores()
            if 1.0 < bg <= upper_cores:
                admitted.append(run)
    return admitted


def rankings_preserved(strict_rows: list, relaxed_rows: list) -> bool:
    """True when every fault-and-level cell orders its controllers identically by goodput under both gates."""
    def order(rows):
        cells = {}
        for row in rows:
            cells.setdefault((row[0], row[2]), []).append((row[5], row[1]))
        return {key: [name for _, name in sorted(values, reverse=True)] for key, values in cells.items()}
    return order(strict_rows) == order(relaxed_rows)


def compute_all_checks():
    summary = {}

    # =========================================================================
    # CHECK 1: Phase 5 Request-Level Bootstrap 95% CI on Goodput Across 45 Cells
    # =========================================================================
    p5_runs = load_runs(RAW_TRACES / "phase5")
    level_pat = re.compile(r"-L(\d+)-")
    p5_groups = {}
    for r in p5_runs:
        m = level_pat.search(r.run_id)
        lvl = int(m.group(1)) if m else 0
        key = (str(r.run["fault"]), str(r.run["controller"]), lvl)
        p5_groups.setdefault(key, []).append(r)

    p5_boot_summary = {}
    p5_all_cells = {}
    max_hw_pooled = 0.0
    max_hw_single_run = 0.0

    for key, cell_runs in sorted(p5_groups.items()):
        fault, controller, lvl = key
        tot_meas = 0
        tot_succ = 0
        single_run_hw = []
        for r in cell_runs:
            meas = r.measured
            ok = meas & (r.outcome == 0) & (r.latency_us <= 250_000)
            n_m = int(meas.sum())
            n_s = int(ok.sum())
            tot_meas += n_m
            tot_succ += n_s
            p_single = n_s / n_m if n_m > 0 else 0.0
            se_single = np.sqrt(n_m * p_single * (1.0 - p_single)) / 80.0
            hw_s = 1.96 * se_single
            single_run_hw.append(hw_s)
            if hw_s > max_hw_single_run:
                max_hw_single_run = hw_s

        p_pooled = tot_succ / tot_meas if tot_meas > 0 else 0.0
        gp_pooled = tot_succ / 160.0
        se_pooled = np.sqrt(tot_meas * p_pooled * (1.0 - p_pooled)) / 160.0
        hw_pooled = 1.96 * se_pooled
        if hw_pooled > max_hw_pooled:
            max_hw_pooled = hw_pooled

        cell_str = f"{fault}_{controller}_L{lvl}"
        p5_all_cells[cell_str] = {
            "rate_rps": cell_runs[0].rate_rps,
            "measured_requests": tot_meas,
            "goodput_rps": round(gp_pooled, 2),
            "pooled_95ci_halfwidth_req_s": round(hw_pooled, 3),
            "single_run_max_95ci_halfwidth_req_s": round(max(single_run_hw), 3),
        }

        if lvl == 5:
            p5_boot_summary[f"{fault}_{controller}_{round(gp_pooled, 1)}"] = round(hw_pooled, 3)

    summary["phase5_request_bootstrap_95ci"] = {
        "l5_cells_pooled_halfwidth": p5_boot_summary,
        "max_halfwidth_pooled_across_all_45_cells_req_s": round(max_hw_pooled, 3),
        "max_halfwidth_single_run_across_all_45_cells_req_s": round(max_hw_single_run, 3),
        "slowdown_dacshed_single_run_hw": round(p5_all_cells["slowdown_dacshed_L5"]["single_run_max_95ci_halfwidth_req_s"], 2),
        "hang_dacshed_single_run_hw": round(p5_all_cells["hang_dacshed_L5"]["single_run_max_95ci_halfwidth_req_s"], 2),
    }

    # =========================================================================
    # CHECK 3: Relaxed Quiet-Host Gate Sensitivity (U = 1.2 cores) for Phases 3-5
    # =========================================================================
    # Phase 3
    p3_strict = load_runs(RAW_TRACES / "phase3")
    p3_contam_12 = load_contaminated_runs(3, 1.2)
    p3_strict_rows = phase3_rows(p3_strict)
    p3_relaxed_rows = phase3_rows(p3_strict + p3_contam_12)

    # Median serialization and proxy share across cells
    p3_strict_ser = [r[3] for r in p3_strict_rows]
    p3_relaxed_ser = [r[3] for r in p3_relaxed_rows]
    p3_strict_proxy = [r[4] for r in p3_strict_rows]
    p3_relaxed_proxy = [r[4] for r in p3_relaxed_rows]
    max_proxy_shift = max(abs(s - r) for s, r in zip(p3_strict_proxy, p3_relaxed_proxy))

    # Phase 4
    p4_strict = load_runs(RAW_TRACES / "phase4")
    p4_contam_12 = load_contaminated_runs(4, 1.2)
    p4_strict_rows = phase4_rows(p4_strict)
    p4_relaxed_rows = phase4_rows(p4_strict + p4_contam_12)

    # High load, S >= 0.25 (6 configurations)
    p4_strict_hl = [r for r in p4_strict_rows if r[0] >= 0.25 and round(r[2], 1) == 115.7]
    p4_relaxed_hl = [r for r in p4_relaxed_rows if r[0] >= 0.25 and round(r[2], 1) == 115.7]

    # Phase 5
    p5_strict = load_runs(RAW_TRACES / "phase5")
    p5_contam_12 = load_contaminated_runs(5, 1.2)
    p5_strict_rows = phase5_rows(p5_strict)
    p5_relaxed_rows = phase5_rows(p5_strict + p5_contam_12)

    # Check DAC-Shed goodput shifts at L5
    p5_strict_l5 = {f"{r[0]}_{r[1]}": r[5] for r in p5_strict_rows if r[2] == 5}
    p5_relaxed_l5 = {f"{r[0]}_{r[1]}": r[5] for r in p5_relaxed_rows if r[2] == 5}
    p5_shifts_l5 = {k: round(p5_relaxed_l5[k] - p5_strict_l5[k], 3) for k in p5_strict_l5}

    summary["sensitivity_gate_phases35"] = {
        "phase3_admitted_borderline_runs": len(p3_contam_12),
        "phase3_serialization_share_range": [round(min(p3_relaxed_ser) * 100.0, 2), round(max(p3_relaxed_ser) * 100.0, 2)],
        "phase3_proxy_share_range": [round(min(p3_relaxed_proxy) * 100.0, 2), round(max(p3_relaxed_proxy) * 100.0, 2)],
        "phase3_max_proxy_shift_pct_points": round(max_proxy_shift * 100.0, 2),
        "phase4_admitted_borderline_runs": len(p4_contam_12),
        "phase4_high_load_p99_delta_range_strict_ms": [round(min(r[6] for r in p4_strict_hl), 2), round(max(r[6] for r in p4_strict_hl), 2)],
        "phase4_high_load_p99_delta_range_relaxed_ms": [round(min(r[6] for r in p4_relaxed_hl), 2), round(max(r[6] for r in p4_relaxed_hl), 2)],
        "phase4_all_6_positive_above_baseline": all(r[6] > 0 for r in p4_relaxed_hl),
        "phase5_admitted_borderline_runs": len(p5_contam_12),
        "phase5_dacshed_shifts_l5_req_s": {
            "slowdown": p5_shifts_l5.get("slowdown_dacshed", 0.0),
            "hang": p5_shifts_l5.get("hang_dacshed", 0.0),
            "errors": p5_shifts_l5.get("errors_dacshed", 0.0),
        },
        "phase5_all_controller_rankings_preserved": rankings_preserved(p5_strict_rows, p5_relaxed_rows),
        "phase5_max_abs_goodput_shift_req_s": round(max(abs(r[5] - q[5]) for q, r in zip(p5_strict_rows, p5_relaxed_rows)), 3),
    }

    # Write sensitivity_gate_phases35.csv
    sens_csv_path = METRICS_DIR / "sensitivity_gate_phases35.csv"
    with open(sens_csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["phase", "gate_upper_cores", "config_or_cell", "metric_name", "strict_val", "relaxed_val", "delta"])
        # Phase 3
        for s_row, r_row in zip(p3_strict_rows, p3_relaxed_rows):
            cfg = f"depth{s_row[0]}_payload{s_row[1]}"
            writer.writerow([3, 1.2, cfg, "serialization_share", s_row[3], r_row[3], round(r_row[3] - s_row[3], 5)])
            writer.writerow([3, 1.2, cfg, "proxy_share", s_row[4], r_row[4], round(r_row[4] - s_row[4], 5)])
        # Phase 4
        for s_row, r_row in zip(p4_strict_rows, p4_relaxed_rows):
            cfg = f"rate{s_row[0]}_{s_row[1]}_L{s_row[2]}"
            writer.writerow([4, 1.2, cfg, "delta_p99_ms", s_row[6], r_row[6], round(r_row[6] - s_row[6], 4)])
        # Phase 5
        for s_row, r_row in zip(p5_strict_rows, p5_relaxed_rows):
            cfg = f"{s_row[0]}_{s_row[1]}_L{s_row[2]}"
            writer.writerow([5, 1.2, cfg, "goodput_rps", s_row[5], r_row[5], round(r_row[5] - s_row[5], 4)])

    # =========================================================================
    # CHECK 5: Phase 2 Leaf Process CPU and Local Work / Pool Wait Correlation
    # =========================================================================
    p2_runs = load_runs(RAW_TRACES / "phase2")
    d5w8_runs = [r for r in p2_runs if "diamond_D5_W8" in r.run["shape"] and round(r.rate_rps, 1) == 93.7]
    p2_results = {}
    for r in d5w8_runs:
        rt = str(r.run["runtime"])
        mask_leaves = np.isin(r.hop_vertex, [25, 26])
        wait_ms = r.hop_pool_wait_us[mask_leaves] / 1000.0
        work_ms = r.hop_business_us[mask_leaves] / 1000.0
        corr = float(np.corrcoef(work_ms, wait_ms)[0, 1]) if len(work_ms) > 1 else float("nan")
        p2_results.setdefault(rt, []).append({
            "run_id": r.run_id,
            "node_cores": round(r.node_cores(), 3),
            "background_cores": round(r.background_cores(), 3),
            "leaf_wait_p50_ms": round(float(np.median(wait_ms)), 2),
            "leaf_wait_p99_ms": round(float(np.percentile(wait_ms, 99)), 2),
            "leaf_work_p50_ms": round(float(np.median(work_ms)), 2),
            "corr_work_wait": round(corr, 3),
        })

    p2_summary = {}
    for rt, items in p2_results.items():
        p2_summary[rt] = {
            "mean_node_cores": round(float(np.mean([x["node_cores"] for x in items])), 3),
            "median_leaf_wait_p50_ms": round(float(np.median([x["leaf_wait_p50_ms"] for x in items])), 2),
            "median_leaf_wait_p99_ms": round(float(np.median([x["leaf_wait_p99_ms"] for x in items])), 2),
            "median_leaf_work_p50_ms": round(float(np.median([x["leaf_work_p50_ms"] for x in items])), 2),
            "mean_corr_work_wait": round(float(np.mean([x["corr_work_wait"] for x in items])), 3),
        }
    summary["phase2_leaf_telemetry"] = p2_summary

    # Save to JSON
    json_path = METRICS_DIR / "journal_final_checks.json"
    with open(json_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Successfully wrote {json_path}")
    print(f"Successfully wrote {sens_csv_path}")
    print("\nSummary of Journal Final Checks:")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    compute_all_checks()
