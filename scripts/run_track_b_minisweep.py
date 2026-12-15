#!/usr/bin/env python3
"""Targeted live physical-testbed mini-sweeps for Paper 2 (Track B).

Performs:
1. Physical Knee Mini-Sweep: 5 load points on chain_D2 (100, 200, 260, 280, 310 rps)
   and chain_D8 (25, 50, 65, 75, 85 rps) using the physical gRPC testbed.
2. Go vs. Python CPU Crossover: chain_D4 under Python (burn 0.1, 0.5, 1.0) and Go (burn 1.0)
   to empirically verify the f*_0 = 48.1% crossover predicted by Eq. 4.
3. Live Overload Controllers at L5: chain_D4 at 154.2 rps under slowdown, errors, and hang
   for static_cb, naive_retry, dagor, breakwater, and dacshed_retry.
"""

import csv
import os
import sys
import time
from pathlib import Path

# Allow realistic desktop testbed runs under active session
os.environ.setdefault("R4_CONTAMINATION_LIMIT", "4.0")

# Add src to path
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from campaign_matrix import stable_seed
from mesh_config import (
    CONTROLLER_BREAKWATER,
    CONTROLLER_DACSHED_RETRY,
    CONTROLLER_DAGOR,
    CONTROLLER_NAIVE_RETRY,
    CONTROLLER_STATIC_CB,
    FAULT_ERRORS,
    FAULT_HANG,
    FAULT_NONE,
    FAULT_SLOWDOWN,
    RUNTIME_GO_SYNC,
    RUNTIME_SYNC,
    RunSpec,
)
from result_loader import load_run
from run_single import STATUS_OK, execute_run

RESULTS_ROOT = Path(__file__).resolve().parent.parent / "results" / "track_b"
RESULTS_ROOT.mkdir(parents=True, exist_ok=True)

DURATION_S = 15.0
WARMUP_S = 2.0
POOL_SIZE = 8
SERVICE_MEAN_MS = 10.0
SERVICE_SIGMA = 0.5


_SLOT_COUNTER = 0


def run_one_point(run: RunSpec, target_dir: Path) -> dict:
    global _SLOT_COUNTER
    if target_dir.exists():
        data = load_run(target_dir)
        return {
            "run_id": run.run_id,
            "status": "cached",
            "p50_ms": data.percentile_ms("p50"),
            "p99_ms": data.percentile_ms("p99"),
            "p99.9_ms": data.percentile_ms("p999"),
            "goodput_rps": float(data.summary.get("ok", 0.0)) / data.measured_span_s,
            "timeout_frac": data.timeout_fraction(),
            "root_pool_util": data.measured_root_pool_utilization(),
        }

    # Rotate port slots across sequential runs to avoid kernel TIME_WAIT collisions
    time.sleep(2.0)
    for attempt in range(3):
        slot = (_SLOT_COUNTER + attempt) % 8
        if target_dir.exists():
            import shutil
            shutil.rmtree(target_dir)
        contam = target_dir.with_name(target_dir.name + ".contaminated")
        if contam.exists():
            import shutil
            shutil.rmtree(contam)
        status = execute_run(run, target_dir, slot=slot, should_abort=lambda: False)
        if status == STATUS_OK:
            break
        time.sleep(3.0)
    _SLOT_COUNTER += 1

    if status != STATUS_OK:
        return {"run_id": run.run_id, "status": status}

    data = load_run(target_dir)
    return {
        "run_id": run.run_id,
        "status": status,
        "p50_ms": data.percentile_ms("p50"),
        "p99_ms": data.percentile_ms("p99"),
        "p99.9_ms": data.percentile_ms("p999"),
        "goodput_rps": float(data.summary.get("ok", 0.0)) / data.measured_span_s,
        "timeout_frac": data.timeout_fraction(),
        "root_pool_util": data.measured_root_pool_utilization(),
    }


def run_knee_sweeps():
    print("=== Track B.1: Physical Testbed Knee Sweeps ===")
    out_csv = RESULTS_ROOT / "physical_knee_sweep.csv"
    points = [
        # (shape, topo, depth, rate)
        ("chain_D2", "chain", 2, 100.0),
        ("chain_D2", "chain", 2, 200.0),
        ("chain_D2", "chain", 2, 260.0),
        ("chain_D2", "chain", 2, 280.0),
        ("chain_D2", "chain", 2, 310.0),
        ("chain_D8", "chain", 8, 25.0),
        ("chain_D8", "chain", 8, 50.0),
        ("chain_D8", "chain", 8, 65.0),
        ("chain_D8", "chain", 8, 75.0),
        ("chain_D8", "chain", 8, 85.0),
    ]

    results = []
    for shape, topo, depth, rate in points:
        run_id = f"knee-{shape}-rate{int(rate)}"
        run = RunSpec(
            run_id=run_id,
            phase=8,
            topology=topo,
            shape=shape,
            topology_args={"depth": depth},
            runtime=RUNTIME_SYNC,
            arrival_rate_rps=rate,
            duration_s=DURATION_S,
            warmup_s=WARMUP_S,
            payload_bytes=64,
            pool_size=POOL_SIZE,
            service_mean_ms=SERVICE_MEAN_MS,
            service_sigma=SERVICE_SIGMA,
            cpu_burn_fraction=0.1,
            replicate=1,
            seed=stable_seed(run_id),
        )
        print(f"Running {run_id} ({rate} req/s)...", flush=True)
        res = run_one_point(run, RESULTS_ROOT / run_id)
        res["shape"] = shape
        res["rate_rps"] = rate
        results.append(res)
        print(f" -> {res}")

    with out_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["shape", "rate_rps", "run_id", "status", "p50_ms", "p99_ms", "p99.9_ms", "goodput_rps", "timeout_frac", "root_pool_util"])
        writer.writeheader()
        for r in results:
            writer.writerow(r)
    print(f"Wrote {out_csv}")


def run_crossover_sweeps():
    print("\n=== Track B.2: Go vs Python CPU Crossover Sweep ===")
    out_csv = RESULTS_ROOT / "physical_crossover_sweep.csv"
    cases = [
        # (runtime, burn_fraction, rate_rps)
        (RUNTIME_SYNC, 0.1, 115.7),
        (RUNTIME_SYNC, 0.5, 115.7),
        (RUNTIME_SYNC, 1.0, 115.7),
        (RUNTIME_GO_SYNC, 1.0, 115.7),
        (RUNTIME_SYNC, 0.1, 154.2),
        (RUNTIME_SYNC, 0.5, 154.2),
        (RUNTIME_SYNC, 1.0, 154.2),
        (RUNTIME_GO_SYNC, 1.0, 154.2),
    ]

    results = []
    for runtime, burn, rate in cases:
        run_id = f"crossover-chain_D4-{runtime}-burn{int(burn*100)}-rate{int(rate)}"
        run = RunSpec(
            run_id=run_id,
            phase=9,
            topology="chain",
            shape="chain_D4",
            topology_args={"depth": 4},
            runtime=runtime,
            arrival_rate_rps=rate,
            duration_s=DURATION_S,
            warmup_s=WARMUP_S,
            payload_bytes=64,
            pool_size=POOL_SIZE,
            service_mean_ms=SERVICE_MEAN_MS,
            service_sigma=SERVICE_SIGMA,
            cpu_burn_fraction=burn,
            replicate=1,
            seed=stable_seed(run_id),
        )
        print(f"Running {run_id} ({runtime}, burn={burn}, rate={rate})...", flush=True)
        res = run_one_point(run, RESULTS_ROOT / run_id)
        res["runtime"] = runtime
        res["burn"] = burn
        res["rate_rps"] = rate
        results.append(res)
        print(f" -> {res}")

    with out_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["runtime", "burn", "rate_rps", "run_id", "status", "p50_ms", "p99_ms", "p99.9_ms", "goodput_rps", "timeout_frac", "root_pool_util"])
        writer.writeheader()
        for r in results:
            writer.writerow(r)
    print(f"Wrote {out_csv}")


def run_controller_sweeps():
    print("\n=== Track B.3: Physical Overload Controller Sweep at L5 ===")
    out_csv = RESULTS_ROOT / "physical_controller_sweep.csv"
    controllers = [
        CONTROLLER_STATIC_CB,
        CONTROLLER_NAIVE_RETRY,
        CONTROLLER_DAGOR,
        CONTROLLER_BREAKWATER,
        CONTROLLER_DACSHED_RETRY,
    ]
    faults = [FAULT_SLOWDOWN, FAULT_ERRORS, FAULT_HANG]
    rate = 154.2  # L5 load

    results = []
    for fault in faults:
        for ctrl in controllers:
            retries = 2 if ctrl == CONTROLLER_NAIVE_RETRY else (1 if ctrl == CONTROLLER_DACSHED_RETRY else 0)
            run_id = f"ctrl-chain_D4-{fault}-{ctrl}-L5"
            run = RunSpec(
                run_id=run_id,
                phase=10,
                topology="chain",
                shape="chain_D4",
                topology_args={"depth": 4},
                runtime=RUNTIME_SYNC,
                arrival_rate_rps=rate,
                duration_s=DURATION_S,
                warmup_s=WARMUP_S,
                payload_bytes=64,
                pool_size=POOL_SIZE,
                service_mean_ms=SERVICE_MEAN_MS,
                service_sigma=SERVICE_SIGMA,
                cpu_burn_fraction=0.1,
                replicate=1,
                seed=stable_seed(run_id),
                fault=fault,
                fault_target=2,
                controller=ctrl,
                sla_ms=250.0,
                max_retries=retries,
            )
            print(f"Running {run_id} ({fault}, {ctrl})...", flush=True)
            res = run_one_point(run, RESULTS_ROOT / run_id)
            res["fault"] = fault
            res["controller"] = ctrl
            results.append(res)
            print(f" -> {res}")

    with out_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["fault", "controller", "run_id", "status", "p50_ms", "p99_ms", "p99.9_ms", "goodput_rps", "timeout_frac", "root_pool_util"])
        writer.writeheader()
        for r in results:
            writer.writerow(r)
    print(f"Wrote {out_csv}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("knee", "all"):
        run_knee_sweeps()
    if mode in ("crossover", "all"):
        run_crossover_sweeps()
    if mode in ("controller", "all"):
        run_controller_sweeps()
