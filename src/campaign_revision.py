"""Run matrices for the second revision campaign (Phases 8 to 11), pre-registered in results/revision2/plan.json.

Phase 8  fine, shape-independent load sweep for the saturation horizon (synchronous Python runtime).
Phase 9  workload and stack generality: CPU-heavy service times and a Go vertex runtime, same sweep.
Phase 10 overload controllers: added baselines, ablations, live budget-gated retry, constant sensitivity.
Phase 11 interleaved tracing blocks with a matched baseline in every block.

Load levels in Phases 8 and 9 come from one geometric grid shared by every shape, so the grid does
not depend on the model's capacity. A sweep stops after two consecutive unstable levels.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import random
from dataclasses import dataclass, replace
from typing import Dict, List, Tuple

from campaign_matrix import PHASE5_SLA_MS, analytic_grid, base_run, chain_capacity_rps, stable_seed
from campaign_extra import diamond_shared_leaf
from dag_topology_builder import build_topology
from mesh_config import (
    CONTROLLER_BREAKWATER,
    CONTROLLER_DACSHED,
    CONTROLLER_DACSHED_RETRY,
    CONTROLLER_DAGOR,
    CONTROLLER_DEADLINE_ONLY,
    CONTROLLER_GRADIENT_ONLY,
    CONTROLLER_NAIVE_RETRY,
    CONTROLLER_RETRY_BUDGET,
    CONTROLLER_STATIC_CB,
    EXPORTER_BATCH,
    EXPORTER_NONE,
    EXPORTER_SYNC,
    FAULT_ERRORS,
    FAULT_HANG,
    FAULT_SLOWDOWN,
    NAIVE_RETRY_ATTEMPTS,
    RUNTIME_GO_SYNC,
    RUNTIME_SYNC,
    RunSpec,
)

PHASE_SWEEP = 8
PHASE_GENERALITY = 9
PHASE_CONTROLLERS = 10
PHASE_TRACING = 11
REVISION_PHASES = (PHASE_SWEEP, PHASE_GENERALITY, PHASE_CONTROLLERS, PHASE_TRACING)

GRID_START_RPS = 40.0
GRID_RATIO = 1.12
GRID_MAX_LEVELS = 26
SWEEP_REPLICATES = 2
UNSTABLE_STOP_COUNT = 2

CHAIN_DEPTH = 4
CONTROLLER_LOAD_FRACTIONS = (("L3", 0.5), ("L5", 0.8))
CONTROLLER_REPLICATES = 3
CONTROLLER_FAULTS = (FAULT_SLOWDOWN, FAULT_ERRORS, FAULT_HANG)
MAIN_CONTROLLERS = (
    CONTROLLER_STATIC_CB,
    CONTROLLER_NAIVE_RETRY,
    CONTROLLER_RETRY_BUDGET,
    CONTROLLER_DAGOR,
    CONTROLLER_BREAKWATER,
    CONTROLLER_DEADLINE_ONLY,
    CONTROLLER_GRADIENT_ONLY,
    CONTROLLER_DACSHED,
    CONTROLLER_DACSHED_RETRY,
)
POSITION_CONTROLLERS = (CONTROLLER_NAIVE_RETRY, CONTROLLER_DAGOR, CONTROLLER_DEADLINE_ONLY, CONTROLLER_DACSHED)
POSITION_TARGETS = (1, 3)
DIAMOND_ARGS = {"depth": 3, "width": 4}
DIAMOND_FRACTION = 0.8
SENSITIVITY_SETTINGS: Tuple[Tuple[str, Dict[str, float]], ...] = (
    ("beta70", {"dac_beta": 0.70}),
    ("beta95", {"dac_beta": 0.95}),
    ("thigh2", {"dac_theta_high": 2.0}),
    ("thigh4", {"dac_theta_high": 4.0}),
    ("lmin2", {"dac_min_limit": 2.0}),
    ("lmin8", {"dac_min_limit": 8.0}),
    ("sla150", {"sla_ms": 150.0}),
    ("sla400", {"sla_ms": 400.0}),
)
SENSITIVITY_FAULTS = (FAULT_SLOWDOWN, FAULT_HANG)

TRACING_LOADS = (("low", 0.2, 3), ("high", 0.6, 5))
TRACING_CONFIGS = (
    (EXPORTER_NONE, 0.0),
    (EXPORTER_BATCH, 0.10),
    (EXPORTER_SYNC, 0.10),
    (EXPORTER_BATCH, 0.25),
    (EXPORTER_SYNC, 0.25),
    (EXPORTER_BATCH, 1.00),
    (EXPORTER_SYNC, 1.00),
)
PERCENT = 100


@dataclass(frozen=True)
class Sweep:
    """One shape under one runtime and work model, swept upward over the shared grid."""

    key: str
    topology: str
    shape: str
    args: Dict[str, int]
    runtime: str
    burn_fraction: float


PHASE9_LATTICE_SHIFT = 20
PHASE9_START_SHARE = 0.4


def shared_grid() -> List[float]:
    return [round(GRID_START_RPS * GRID_RATIO ** step, 3) for step in range(GRID_MAX_LEVELS)]


def phase9_rate(level: int) -> float:
    """Phase 9 uses the same lattice, extended downward by PHASE9_LATTICE_SHIFT points (to about 4 req/s)."""
    return round(GRID_START_RPS * GRID_RATIO ** (level - 1 - PHASE9_LATTICE_SHIFT), 3)


def phase9_start_level(sweep: "Sweep") -> int:
    """First lattice level at or above 0.4 x the predicted capacity (plan amendment of 2026-11-02, before any Phase 9 run)."""
    from binding_resource import capacity_limits
    capacity = capacity_limits(build_topology(sweep.topology, sweep.args), sweep.runtime, sweep.burn_fraction).capacity_rps
    level = 1
    while phase9_rate(level) < PHASE9_START_SHARE * capacity:
        level += 1
    return level


SWEEP_SHAPES = (
    ("chain", "chain_D2", {"depth": 2}),
    ("chain", "chain_D4", {"depth": 4}),
    ("chain", "chain_D8", {"depth": 8}),
    ("scatter_gather", "sg_D3_F4", {"depth": 3, "fanout": 4}),
    ("diamond", "diamond_D3_W4", {"depth": 3, "width": 4}),
    ("diamond", "diamond_D3_W8", {"depth": 3, "width": 8}),
)
GENERALITY_SHAPES = (
    ("chain", "chain_D4", {"depth": 4}),
    ("chain", "chain_D8", {"depth": 8}),
    ("diamond", "diamond_D3_W8", {"depth": 3, "width": 8}),
)
GENERALITY_WORK = (
    (RUNTIME_SYNC, 0.5),
    (RUNTIME_SYNC, 1.0),
    (RUNTIME_GO_SYNC, 0.1),
    (RUNTIME_GO_SYNC, 1.0),
)


def burn_tag(fraction: float) -> str:
    return f"burn{round(fraction * PERCENT):03d}"


def phase8_sweeps() -> List[Sweep]:
    return [Sweep(f"{label}-{RUNTIME_SYNC}-{burn_tag(0.1)}", topo, label, args, RUNTIME_SYNC, 0.1)
            for topo, label, args in SWEEP_SHAPES]


def phase9_sweeps() -> List[Sweep]:
    sweeps = []
    for runtime, burn in GENERALITY_WORK:
        for topo, label, args in GENERALITY_SHAPES:
            sweeps.append(Sweep(f"{label}-{runtime}-{burn_tag(burn)}", topo, label, args, runtime, burn))
    return sweeps


def sweep_run(phase: int, sweep: Sweep, level: int, rate: float, replicate: int) -> RunSpec:
    run_id = f"p{phase}-{sweep.key}-G{level:02d}-r{replicate}"
    run = base_run(phase, run_id, sweep.shape, dict(sweep.args), rate, replicate)
    return replace(run, topology=sweep.topology, runtime=sweep.runtime, cpu_burn_fraction=sweep.burn_fraction)


def sweep_level_runs(phase: int, sweep: Sweep, level: int) -> List[RunSpec]:
    rate = phase9_rate(level) if phase == PHASE_GENERALITY else shared_grid()[level - 1]
    return [sweep_run(phase, sweep, level, rate, rep) for rep in range(1, SWEEP_REPLICATES + 1)]


def sweeps_for(phase: int) -> List[Sweep]:
    return phase8_sweeps() if phase == PHASE_SWEEP else phase9_sweeps()


def retries_for(controller: str) -> int:
    if controller in (CONTROLLER_NAIVE_RETRY, CONTROLLER_RETRY_BUDGET):
        return NAIVE_RETRY_ATTEMPTS
    if controller == CONTROLLER_DACSHED_RETRY:
        return 1
    return 0


def controller_run(run_id: str, args: Dict[str, int], topology: str, rate: float, replicate: int,
                   setup: Dict[str, object]) -> RunSpec:
    label = f"{topology}_D{args['depth']}" + (f"_W{args['width']}" if "width" in args else "")
    run = base_run(PHASE_CONTROLLERS, run_id, label, dict(args), rate, replicate)
    controller = str(setup["controller"])
    extra = dict(setup.get("extra", {}))
    sla = float(extra.pop("sla_ms", PHASE5_SLA_MS))
    return replace(run, topology=topology, fault=str(setup["fault"]), fault_target=int(setup["target"]),
                   controller=controller, sla_ms=sla, max_retries=retries_for(controller), extra=extra)


def phase10_main() -> List[RunSpec]:
    capacity = chain_capacity_rps(CHAIN_DEPTH)
    runs = []
    for fault in CONTROLLER_FAULTS:
        for level, fraction in CONTROLLER_LOAD_FRACTIONS:
            for controller in MAIN_CONTROLLERS:
                for rep in range(1, CONTROLLER_REPLICATES + 1):
                    run_id = f"p10-main-{fault}-{controller}-{level}-r{rep}"
                    setup = {"controller": controller, "fault": fault, "target": 2}
                    runs.append(controller_run(run_id, {"depth": CHAIN_DEPTH}, "chain",
                                               round(capacity * fraction, 3), rep, setup))
    return runs


def phase10_position() -> List[RunSpec]:
    rate = round(chain_capacity_rps(CHAIN_DEPTH) * 0.8, 3)
    runs = []
    for target in POSITION_TARGETS:
        for controller in POSITION_CONTROLLERS:
            for rep in range(1, CONTROLLER_REPLICATES + 1):
                run_id = f"p10-pos{target}-{FAULT_SLOWDOWN}-{controller}-L5-r{rep}"
                setup = {"controller": controller, "fault": FAULT_SLOWDOWN, "target": target}
                runs.append(controller_run(run_id, {"depth": CHAIN_DEPTH}, "chain", rate, rep, setup))
    return runs


def phase10_diamond() -> List[RunSpec]:
    rate = round(analytic_grid(build_topology("diamond", DIAMOND_ARGS))["pool_limit_rps"] * DIAMOND_FRACTION, 3)
    target = diamond_shared_leaf(DIAMOND_ARGS["depth"], DIAMOND_ARGS["width"])
    runs = []
    for controller in POSITION_CONTROLLERS:
        for rep in range(1, CONTROLLER_REPLICATES + 1):
            run_id = f"p10-diamond-{FAULT_SLOWDOWN}-{controller}-L5-r{rep}"
            setup = {"controller": controller, "fault": FAULT_SLOWDOWN, "target": target}
            runs.append(controller_run(run_id, dict(DIAMOND_ARGS), "diamond", rate, rep, setup))
    return runs


def phase10_sensitivity() -> List[RunSpec]:
    rate = round(chain_capacity_rps(CHAIN_DEPTH) * 0.8, 3)
    runs = []
    for fault in SENSITIVITY_FAULTS:
        for name, extra in SENSITIVITY_SETTINGS:
            for rep in range(1, CONTROLLER_REPLICATES + 1):
                run_id = f"p10-sens-{name}-{fault}-{CONTROLLER_DACSHED}-L5-r{rep}"
                setup = {"controller": CONTROLLER_DACSHED, "fault": fault, "target": 2, "extra": extra}
                runs.append(controller_run(run_id, {"depth": CHAIN_DEPTH}, "chain", rate, rep, setup))
    return runs


def phase10_runs() -> List[RunSpec]:
    """Main grid first, interleaved by replicate so a partial phase still covers every cell."""
    main = sorted(phase10_main(), key=lambda run: (run.replicate, run.run_id))
    return main + phase10_position() + phase10_diamond() + phase10_sensitivity()


def phase11_runs() -> List[RunSpec]:
    capacity = chain_capacity_rps(CHAIN_DEPTH)
    runs = []
    for load_name, fraction, blocks in TRACING_LOADS:
        rate = round(capacity * fraction, 3)
        for block in range(1, blocks + 1):
            order = list(TRACING_CONFIGS)
            random.Random(stable_seed(f"p11-{load_name}-{block}")).shuffle(order)
            for exporter, sampling in order:
                run_id = f"p11-{load_name}-b{block}-{exporter}-rate{round(sampling * PERCENT)}"
                run = base_run(PHASE_TRACING, run_id, f"chain_D{CHAIN_DEPTH}", {"depth": CHAIN_DEPTH}, rate, block)
                runs.append(replace(run, tracing_rate=sampling, trace_exporter=exporter))
    return runs


def interleave_tracing(runs: List[RunSpec]) -> List[RunSpec]:
    """Alternates high-load and low-load blocks so neither load is confined to one time of day."""
    blocks: Dict[Tuple[str, int], List[RunSpec]] = {}
    for run in runs:
        fields = run.run_id.split("-")
        blocks.setdefault((fields[1], int(fields[2][1:])), []).append(run)
    high = [key for key in blocks if key[0] == "high"]
    low = [key for key in blocks if key[0] == "low"]
    order: List[Tuple[str, int]] = []
    for index in range(max(len(high), len(low))):
        order.extend(high[index:index + 1] + low[index:index + 1])
    return [run for key in order for run in blocks[key]]
