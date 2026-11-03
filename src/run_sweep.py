"""Runs the revision campaign: the upward load sweeps (Phases 8, 9) and the fixed matrices (Phases 10, 11).

A sweep visits the shared grid from the lowest level upward, runs every replicate of a level, and
stops after UNSTABLE_STOP_COUNT consecutive unstable levels. A level is unstable under the paper's
rule: mean root pool utilization of at least 0.9, or mean timeout fraction above 1%. The rule and the
grid were fixed in results/revision2/plan.json before the first run. Completed runs are recorded in
each phase's manifest, so the runner resumes where it stopped.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import argparse
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, List

import numpy as np

from campaign_revision import (
    GRID_MAX_LEVELS,
    PHASE_CONTROLLERS,
    PHASE_GENERALITY,
    PHASE_SWEEP,
    PHASE_TRACING,
    UNSTABLE_STOP_COUNT,
    Sweep,
    interleave_tracing,
    phase9_start_level,
    phase10_runs,
    phase11_runs,
    sweep_level_runs,
    sweeps_for,
)
from host_gate import ALIGNED_BUSY_PERCENT, wait_for_quiet_host
from mesh_config import RunSpec
from result_loader import load_run
from run_campaign import RESULTS_ROOT, RETRY_PAUSE_S, RUN_OVERHEAD_S, make_logger, run_one
from run_single import STATUS_ABORTED, STATUS_OK
from storage_manifest import completed_run_ids

UTILIZATION_LIMIT = 0.9
TIMEOUT_LIMIT = 0.01


class DeadlineReached(Exception):
    """Raised to unwind the runner when the hard stop time is reached."""


def level_is_unstable(run_dirs: List[Path]) -> bool:
    runs = [load_run(path) for path in run_dirs]
    utilization = float(np.nanmean([run.measured_root_pool_utilization() for run in runs]))
    timeouts = float(np.mean([run.timeout_fraction() for run in runs]))
    return not (utilization < UTILIZATION_LIMIT and timeouts <= TIMEOUT_LIMIT)


class Runner:
    def __init__(self, phase: int, deadline: datetime):
        self.deadline = deadline
        self.root = RESULTS_ROOT / "raw_traces" / f"phase{phase}"
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest = self.root / "manifest.jsonl"
        self.log = make_logger(self.root / "campaign.log")

    def past_deadline(self) -> bool:
        return datetime.now(self.deadline.tzinfo) >= self.deadline

    def complete(self, runs: List[RunSpec]) -> None:
        """Runs every listed run to an accepted result, retrying contaminated attempts."""
        while True:
            done = completed_run_ids(self.manifest)
            pending = [run for run in runs if run.run_id not in done]
            if not pending:
                return
            progressed = False
            for slot, run in enumerate(pending):
                finish_by = datetime.now(self.deadline.tzinfo) + timedelta(seconds=run.duration_s + RUN_OVERHEAD_S)
                if self.past_deadline() or finish_by > self.deadline:
                    raise DeadlineReached()
                if not wait_for_quiet_host(self.past_deadline, self.log, ALIGNED_BUSY_PERCENT):
                    raise DeadlineReached()
                status = run_one(run, self.root, slot, self.past_deadline, self.manifest, self.log)
                if status == STATUS_ABORTED:
                    raise DeadlineReached()
                progressed = progressed or status == STATUS_OK
            if not progressed:
                time.sleep(RETRY_PAUSE_S)

    def sweep(self, phase: int, sweep: Sweep) -> None:
        unstable_streak = 0
        first = phase9_start_level(sweep) if phase == PHASE_GENERALITY else 1
        for level in range(first, first + GRID_MAX_LEVELS):
            runs = sweep_level_runs(phase, sweep, level)
            self.complete(runs)
            unstable = level_is_unstable([self.root / run.run_id for run in runs])
            unstable_streak = unstable_streak + 1 if unstable else 0
            self.log(f"sweep {sweep.key} level {level} rate {runs[0].arrival_rate_rps} unstable={unstable}")
            if unstable_streak >= UNSTABLE_STOP_COUNT:
                self.log(f"sweep {sweep.key} stopped after level {level}")
                return
        self.log(f"sweep {sweep.key} reached the top of the grid")


def run_phase(phase: int, deadline: datetime) -> None:
    runner = Runner(phase, deadline)
    runner.log(f"phase={phase} start deadline={deadline.isoformat()}")
    if phase in (PHASE_SWEEP, PHASE_GENERALITY):
        for sweep in sweeps_for(phase):
            runner.sweep(phase, sweep)
    elif phase == PHASE_CONTROLLERS:
        runner.complete(phase10_runs())
    elif phase == PHASE_TRACING:
        runner.complete(interleave_tracing(phase11_runs()))
    runner.log(f"phase={phase} all planned runs are complete")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run revision phases in order.")
    parser.add_argument("--phases", type=int, nargs="+", required=True)
    parser.add_argument("--deadline", required=True, help="ISO 8601 timestamp with offset")
    return parser.parse_args(argv)


def main(argv: List[str]) -> int:
    args = parse_args(argv)
    deadline = datetime.fromisoformat(args.deadline)
    try:
        for phase in args.phases:
            run_phase(phase, deadline)
    except DeadlineReached:
        print("deadline reached; stopping", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
