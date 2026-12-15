#!/usr/bin/env python3
"""
Sequential hardware & simulation validation sweeps for Paper 2 (IJWMIP).

Modes:
  oos         Out-of-sample M0/LQN/M2/DES vs live gRPC validation on 4 unseen DAGs
  knee        Dense physical knee sweeps past rho >= 0.90 on chain_D2, D4, D8, diamond_D3_W8
  diamond_go  diamond_D3_W8 and diamond_D5_W8 under sync, hybrid, and compiled go_sync
  controllers Fixed rotating-slot 3-rep controller sweep at 154.2 req/s (7 controllers x 3 faults)
  tracing     Interleaved 5-block matched-background Phase 4 tracing sweep at 115.7 req/s
"""
import csv
import math
import os
import random
import shutil
import statistics
import sys
import time
from pathlib import Path

os.environ.setdefault("R4_CONTAMINATION_LIMIT", "4.0")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from analytical_dag_model import ModelParams, predict as m0_predict  # noqa: E402
from campaign_matrix import analytic_grid, stable_seed  # noqa: E402
from dag_topology_builder import build_topology  # noqa: E402
from des_holding_model import HoldingSimulation, SimParams  # noqa: E402
from lqn_style_model import lqn_mean_response_ms  # noqa: E402
from mesh_config import (  # noqa: E402
    CONTROLLER_BREAKWATER,
    CONTROLLER_DACSHED,
    CONTROLLER_DACSHED_RETRY,
    CONTROLLER_DAGOR,
    CONTROLLER_NAIVE_RETRY,
    CONTROLLER_NONE,
    CONTROLLER_RETRY_BUDGET,
    CONTROLLER_STATIC_CB,
    EXPORTER_BATCH,
    EXPORTER_NONE,
    EXPORTER_SYNC,
    FAULT_ERRORS,
    FAULT_HANG,
    FAULT_NONE,
    FAULT_SLOWDOWN,
    RUNTIME_GO_SYNC,
    RUNTIME_HYBRID,
    RUNTIME_SYNC,
    RunSpec,
)
from moment_model import root_quantile_ms as m2_predict  # noqa: E402
from result_loader import load_run  # noqa: E402
from run_single import PORT_SLOT_COUNT, STATUS_OK, execute_run  # noqa: E402

RUNS_ROOT = ROOT / "results" / "journal_validation"
METRICS_DIR = ROOT / "results" / "metrics"
TRACK_B = ROOT / "results" / "track_b"
RUNS_ROOT.mkdir(parents=True, exist_ok=True)
TRACK_B.mkdir(parents=True, exist_ok=True)

PARAMS = ModelParams(pool_size=8, service_mean_ms=10.0, service_sigma=0.5, net_hop_ms=0.5, cpu_per_visit_ms=1.5, host_cores=8)
SIM_PARAMS = SimParams(pool_size=8, service_mean_ms=10.0, service_sigma=0.5, net_hop_ms=0.5, requests=40_000, warmup_requests=4_000)

_SLOT = 0


def run_phys(run: RunSpec, folder: Path):
    global _SLOT
    if folder.exists() and (folder / "summary.json").exists():
        return load_run(folder), "cached"
    time.sleep(1.5)
    status = "failed"
    for attempt in range(4):
        slot = (_SLOT + attempt) % PORT_SLOT_COUNT
        if folder.exists():
            shutil.rmtree(folder)
        contam = folder.with_name(folder.name + ".contaminated")
        if contam.exists():
            shutil.rmtree(contam)
        status = execute_run(run, folder, slot=slot, should_abort=lambda: False)
        if status == STATUS_OK:
            break
        time.sleep(3.0)
    _SLOT = (_SLOT + 1) % PORT_SLOT_COUNT
    if status != STATUS_OK:
        return None, status
    return load_run(folder), status


def sla_stats(data, sla_ms: float = 250.0):
    meas = data.measured
    n_meas = int(meas.sum())
    if n_meas == 0:
        return 0.0, 0.0, 0.0, 0.0, float("nan")
    lat_ms = data.latency_us[meas] / 1000.0
    ok_mask = data.outcome[meas] == 0
    within_sla = ok_mask & (lat_ms <= sla_ms)
    late_ok = ok_mask & (lat_ms > sla_ms)
    goodput = float(within_sla.sum()) / data.measured_span_s
    success_frac = float(ok_mask.sum()) / n_meas
    sla_comp = float(within_sla.sum()) / n_meas
    late_frac = float(late_ok.sum()) / n_meas
    ok_lats = lat_ms[ok_mask]
    p999_ok = float(np.percentile(ok_lats, 99.9)) if ok_lats.size else float("nan")
    return goodput, success_frac, sla_comp, late_frac, p999_ok


def run_oos():
    print("\n=== Sweep A: Out-of-Sample M2 Physical + DES Validation ===")
    shapes = [
        ("chain_D5", "chain", {"depth": 5}),
        ("sg_D3_F3", "scatter_gather", {"depth": 3, "fanout": 3}),
        ("diamond_D4_W6", "diamond", {"depth": 4, "width": 6}),
        ("asym_dag", "asym_dag", {}),
    ]
    rows = []
    for label, topo, args in shapes:
        graph = build_topology(topo, args)
        grid = analytic_grid(graph)
        rates = grid["levels_rps"]
        cap = min(grid["pool_limit_rps"], grid["cpu_limit_rps"])
        eval_rates = rates[:4]  # 0.2, 0.4, 0.6, 0.8 of capacity (stable regime)
        for rate in eval_rates:
            m0 = m0_predict(graph, rate, PARAMS)
            lqn_mean = lqn_mean_response_ms(graph, rate, PARAMS)[0]
            m2_p999, m2_mom = m2_predict(graph, rate, PARAMS, 0.999)
            des_lat = HoldingSimulation(graph, rate, SIM_PARAMS).run()
            des_mean = float(np.mean(des_lat))
            des_p999 = float(np.quantile(des_lat, 0.999))
            rep_p50, rep_p99, rep_p999, rep_mean, rep_rho, rep_to = [], [], [], [], [], []
            for rep in (1, 2):
                rid = f"oos-{label}-rate{rate:.1f}-r{rep}"
                spec = RunSpec(
                    run_id=rid, phase=8, topology=topo, shape=label, topology_args=args,
                    runtime=RUNTIME_SYNC, arrival_rate_rps=rate, duration_s=15.0, warmup_s=2.0,
                    payload_bytes=64, pool_size=8, service_mean_ms=10.0, service_sigma=0.5,
                    cpu_burn_fraction=0.1, replicate=rep, seed=stable_seed(rid),
                )
                data, st = run_phys(spec, RUNS_ROOT / rid)
                print(f"  {rid}: {st} p99.9={data.percentile_ms('p999'):.1f}ms rho={data.measured_root_pool_utilization():.3f}", flush=True)
                rep_p50.append(data.percentile_ms("p50"))
                rep_p99.append(data.percentile_ms("p99"))
                rep_p999.append(data.percentile_ms("p999"))
                rep_mean.append(float(np.mean(data.latency_us[data.measured] / 1000.0)))
                rep_rho.append(data.measured_root_pool_utilization())
                rep_to.append(data.timeout_fraction())
            meas_mean = float(np.mean(rep_mean))
            meas_p999 = float(np.mean(rep_p999))
            rows.append({
                "shape": label, "vertices": graph.number_of_nodes(), "capacity_rps": round(cap, 2),
                "rate_rps": round(rate, 2), "rho_pool_meas": round(float(np.mean(rep_rho)), 4),
                "timeout_frac": round(float(np.mean(rep_to)), 5),
                "meas_mean_ms": round(meas_mean, 2), "meas_p999_ms": round(meas_p999, 2),
                "m0_mean_ms": round(m0.root_mean_ms, 2), "m0_p999_ms": round(m0.root_quantiles_ms[0.999], 2),
                "lqn_mean_ms": round(lqn_mean, 2),
                "m2_mean_ms": round(m2_mom.mean, 2), "m2_p999_ms": round(m2_p999, 2),
                "des_mean_ms": round(des_mean, 2), "des_p999_ms": round(des_p999, 2),
                "ratio_m0_p999": round(meas_p999 / m0.root_quantiles_ms[0.999], 4),
                "ratio_m2_p999": round(meas_p999 / m2_p999, 4),
                "ratio_des_p999": round(meas_p999 / des_p999, 4),
            })
    out = METRICS_DIR / "oos_m2_validation.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    stable = [r for r in rows if r["rho_pool_meas"] < 0.9 and r["timeout_frac"] <= 0.01]
    for model, col in (("M0", "ratio_m0_p999"), ("M2", "ratio_m2_p999"), ("DES", "ratio_des_p999")):
        vals = np.array([r[col] for r in stable])
        within = 100.0 * np.mean(np.abs(np.log(vals)) < math.log(1.25))
        print(f"OOS stable ({len(stable)}/{len(rows)}) {model}: med_ratio={np.median(vals):.3f}, MdAPE={100*np.median(np.abs(vals-1)):.1f}%, within1.25={within:.0f}%")
    print(f"Wrote {out}")


def run_knee():
    print("\n=== Sweep B: Physical Knee Sweeps Past Saturation ===")
    grids = [
        ("chain_D2", "chain", {"depth": 2}, [100, 200, 260, 280, 310, 340, 360, 380, 400]),
        ("chain_D4", "chain", {"depth": 4}, [40, 80, 120, 150, 175, 190, 205]),
        ("chain_D8", "chain", {"depth": 8}, [25, 50, 65, 75, 85, 95, 105]),
        ("diamond_D3_W8", "diamond", {"depth": 3, "width": 8}, [30, 50, 70, 80, 90, 100]),
    ]
    rows = []
    for label, topo, args, rates in grids:
        for rate in rates:
            rid = f"knee-{label}-rate{int(rate)}"
            existing = TRACK_B / rid
            folder = existing if (existing.exists() and (existing / "summary.json").exists()) else (RUNS_ROOT / rid)
            spec = RunSpec(
                run_id=rid, phase=8, topology=topo, shape=label, topology_args=args,
                runtime=RUNTIME_SYNC, arrival_rate_rps=float(rate), duration_s=15.0, warmup_s=2.0,
                payload_bytes=64, pool_size=8, service_mean_ms=10.0, service_sigma=0.5,
                cpu_burn_fraction=0.1, replicate=1, seed=stable_seed(rid),
            )
            data, st = run_phys(spec, folder)
            r = {
                "shape": label, "rate_rps": float(rate), "run_id": rid, "status": st,
                "p50_ms": round(data.percentile_ms("p50"), 2),
                "p99_ms": round(data.percentile_ms("p99"), 2),
                "p999_ms": round(data.percentile_ms("p999"), 2),
                "goodput_rps": round(float(data.summary.get("ok", 0.0)) / data.measured_span_s, 2),
                "timeout_frac": round(data.timeout_fraction(), 5),
                "root_pool_util": round(data.measured_root_pool_utilization(), 4),
            }
            rows.append(r)
            print(f"  {r}", flush=True)
    out = TRACK_B / "physical_knee_sweep_v2.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}")


def leaf_telemetry(data, leaf_ids):
    mask = np.isin(data.hop_vertex, leaf_ids)
    wait_ms = data.hop_pool_wait_us[mask] / 1000.0
    work_ms = data.hop_business_us[mask] / 1000.0
    return (
        float(np.median(work_ms)) if work_ms.size else float("nan"),
        float(np.median(wait_ms)) if wait_ms.size else float("nan"),
        float(np.percentile(wait_ms, 99)) if wait_ms.size else float("nan"),
    )


def run_diamond_go():
    print("\n=== Sweep C: Diamond In-Cast Go vs Python sync/hybrid ===")
    cases = [
        ("diamond_D3_W8", 3, 8, [9, 10], 80.0, 0.1, RUNTIME_SYNC),
        ("diamond_D3_W8", 3, 8, [9, 10], 80.0, 0.1, RUNTIME_HYBRID),
        ("diamond_D3_W8", 3, 8, [9, 10], 80.0, 0.1, RUNTIME_GO_SYNC),
        ("diamond_D3_W8", 3, 8, [9, 10], 93.7, 0.1, RUNTIME_SYNC),
        ("diamond_D3_W8", 3, 8, [9, 10], 93.7, 0.1, RUNTIME_HYBRID),
        ("diamond_D3_W8", 3, 8, [9, 10], 93.7, 0.1, RUNTIME_GO_SYNC),
        ("diamond_D3_W8", 3, 8, [9, 10], 80.0, 0.5, RUNTIME_SYNC),
        ("diamond_D3_W8", 3, 8, [9, 10], 80.0, 0.5, RUNTIME_GO_SYNC),
        ("diamond_D5_W8", 5, 8, [25, 26], 93.7, 0.1, RUNTIME_SYNC),
        ("diamond_D5_W8", 5, 8, [25, 26], 93.7, 0.1, RUNTIME_HYBRID),
        ("diamond_D5_W8", 5, 8, [25, 26], 93.7, 0.1, RUNTIME_GO_SYNC),
    ]
    rows = []
    for shape, depth, width, leaf_ids, rate, burn, rt in cases:
        rid = f"dgo-{shape}-{rt}-b{int(burn*100)}-r{int(rate*10)}"
        spec = RunSpec(
            run_id=rid, phase=9, topology="diamond", shape=shape, topology_args={"depth": depth, "width": width},
            runtime=rt, arrival_rate_rps=rate, duration_s=15.0, warmup_s=2.0,
            payload_bytes=64, pool_size=8, service_mean_ms=10.0, service_sigma=0.5,
            cpu_burn_fraction=burn, replicate=1, seed=stable_seed(rid),
        )
        data, st = run_phys(spec, RUNS_ROOT / rid)
        lwork, lwait50, lwait99 = leaf_telemetry(data, leaf_ids)
        r = {
            "shape": shape, "runtime": rt, "rate_rps": rate, "burn": burn, "status": st,
            "p50_ms": round(data.percentile_ms("p50"), 2),
            "p99_ms": round(data.percentile_ms("p99"), 2),
            "p999_ms": round(data.percentile_ms("p999"), 2),
            "goodput_rps": round(float(data.summary.get("ok", 0.0)) / data.measured_span_s, 2),
            "timeout_frac": round(data.timeout_fraction(), 5),
            "root_pool_util": round(data.measured_root_pool_utilization(), 4),
            "node_cores": round(data.node_cores(), 3),
            "leaf_work_p50_ms": round(lwork, 2),
            "leaf_wait_p50_ms": round(lwait50, 2),
            "leaf_wait_p99_ms": round(lwait99, 2),
        }
        rows.append(r)
        print(f"  {r}", flush=True)
    out = TRACK_B / "physical_diamond_go_sweep.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}")


def run_controllers():
    print("\n=== Sweep D: Multi-Replicate Rotating-Slot Physical Controller Sweep (154.2 req/s) ===")
    controllers = [
        CONTROLLER_STATIC_CB,
        CONTROLLER_NAIVE_RETRY,
        CONTROLLER_RETRY_BUDGET,
        CONTROLLER_DAGOR,
        CONTROLLER_BREAKWATER,
        CONTROLLER_DACSHED,
        CONTROLLER_DACSHED_RETRY,
    ]
    faults = [FAULT_SLOWDOWN, FAULT_ERRORS, FAULT_HANG]
    rows = []
    for fault in faults:
        for ctrl in controllers:
            retries = 2 if ctrl == CONTROLLER_NAIVE_RETRY else (1 if ctrl in (CONTROLLER_DACSHED_RETRY, CONTROLLER_RETRY_BUDGET) else 0)
            for rep in (1, 2, 3):
                rid = f"ctrlv2-chain_D4-{fault}-{ctrl}-L5-r{rep}"
                spec = RunSpec(
                    run_id=rid, phase=10, topology="chain", shape="chain_D4", topology_args={"depth": 4},
                    runtime=RUNTIME_SYNC, arrival_rate_rps=154.2, duration_s=18.0, warmup_s=2.0,
                    payload_bytes=64, pool_size=8, service_mean_ms=10.0, service_sigma=0.5,
                    cpu_burn_fraction=0.1, replicate=rep, seed=stable_seed(rid),
                    fault=fault, fault_target=2, controller=ctrl, sla_ms=250.0, max_retries=retries,
                )
                data, st = run_phys(spec, RUNS_ROOT / rid)
                if data is None:
                    r = {"fault": fault, "controller": ctrl, "replicate": rep, "status": st,
                         "goodput_rps": "", "success_frac": "", "sla_compliance": "", "late_frac": "",
                         "p50_ms": "", "p99_ms": "", "p999_ok_ms": "", "timeout_frac": "", "root_pool_util": ""}
                else:
                    gp, sf, sc, lf, p999_ok = sla_stats(data, 250.0)
                    r = {
                        "fault": fault, "controller": ctrl, "replicate": rep, "status": st,
                        "goodput_rps": round(gp, 2), "success_frac": round(sf, 4),
                        "sla_compliance": round(sc, 4), "late_frac": round(lf, 4),
                        "p50_ms": round(data.percentile_ms("p50"), 2),
                        "p99_ms": round(data.percentile_ms("p99"), 2),
                        "p999_ok_ms": round(p999_ok, 2),
                        "timeout_frac": round(data.timeout_fraction(), 5),
                        "root_pool_util": round(data.measured_root_pool_utilization(), 4),
                    }
                rows.append(r)
                print(f"  {fault} {ctrl} r{rep}: {r['status']} gp={r['goodput_rps']} late={r['late_frac']} p999_ok={r['p999_ok_ms']}", flush=True)
    out = TRACK_B / "physical_controller_sweep_v2.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}")


def run_tracing():
    print("\n=== Sweep E: Interleaved Matched-Background Tracing Blocks (115.7 req/s) ===")
    configs = [
        ("none_0", 0.0, EXPORTER_NONE),
        ("sync_025", 0.25, EXPORTER_SYNC),
        ("sync_100", 1.0, EXPORTER_SYNC),
        ("batch_025", 0.25, EXPORTER_BATCH),
        ("batch_100", 1.0, EXPORTER_BATCH),
    ]
    rows = []
    for block in range(1, 6):
        order = list(configs)
        random.Random(20261215 + block).shuffle(order)
        for cname, srate, exporter in order:
            rid = f"trblk-b{block}-{cname}"
            spec = RunSpec(
                run_id=rid, phase=4, topology="chain", shape="chain_D4", topology_args={"depth": 4},
                runtime=RUNTIME_SYNC, arrival_rate_rps=115.7, duration_s=20.0, warmup_s=2.0,
                payload_bytes=64, pool_size=8, service_mean_ms=10.0, service_sigma=0.5,
                cpu_burn_fraction=0.1, replicate=block, seed=stable_seed(rid),
                tracing_rate=srate, trace_exporter=exporter,
            )
            data, st = run_phys(spec, RUNS_ROOT / rid)
            rows.append({
                "block": block, "config": cname, "tracing_rate": srate, "exporter": exporter, "status": st,
                "p50_ms": round(data.percentile_ms("p50"), 2),
                "p99_ms": round(data.percentile_ms("p99"), 2),
                "p999_ms": round(data.percentile_ms("p999"), 2),
                "bg_cores": round(data.background_cores(), 4),
                "node_cores": round(data.node_cores(), 4),
            })
            print(f"  b{block} {cname}: p99={rows[-1]['p99_ms']} p999={rows[-1]['p999_ms']} bg={rows[-1]['bg_cores']}", flush=True)
    out = TRACK_B / "physical_tracing_interleaved.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}")


if __name__ == "__main__":
    modes = sys.argv[1:] or ["oos", "knee", "diamond_go", "controllers", "tracing"]
    for m in modes:
        if m == "oos":
            run_oos()
        elif m == "knee":
            run_knee()
        elif m == "diamond_go":
            run_diamond_go()
        elif m == "controllers":
            run_controllers()
        elif m == "tracing":
            run_tracing()
        else:
            raise SystemExit(f"unknown mode {m}")
