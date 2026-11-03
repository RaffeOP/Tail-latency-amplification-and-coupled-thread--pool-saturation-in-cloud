"""Which resource binds first: the thread pool, one vertex process, or the host CPU.

For root rate lambda, vertex v with visit count nu(v), mean local work s, busy-loop fraction f, holding
time S_v (local work plus the slowest child's mean path, as in the campaign grid), and a per-visit
runtime cost c (RPC handling on both sides of a call), the three capacity limits are
  pool:     lambda_pool(v) = m / (nu(v) * S_v)
  process:  lambda_proc(v) = K / (nu(v) * (f*s + c)),  K = 1 core for a CPython process (one interpreter
            lock), K = min(m, cores) for a Go process
  host:     lambda_host    = H / (sum_v nu(v) * (f*s + c)),  H = usable cores
The binding resource is the one with the smallest limit. Setting the pool and process limits of the
root equal gives the busy fraction at which a Python vertex stops being pool-bound:
  f* = (K * S_v / m - c) / s.
c is measured, not fitted to the outcome: 0.38 ms per visit for Python (Phase 1 node CPU per visit,
median 1.38 ms, minus the 1.0 ms busy loop) and 0.11 ms for Go (pilot run, Phase 9 setup).
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

from dataclasses import dataclass
from typing import Dict

import networkx as nx

from campaign_matrix import visits_and_holds
from mesh_config import DEFAULT_POOL_SIZE, DEFAULT_SERVICE_MEAN_MS, RUNTIME_GO_SYNC

MS_PER_S = 1000.0
HOST_CORES = 8
USABLE_CORE_SHARE = 0.9
RUNTIME_COST_MS = {"sync": 0.38, RUNTIME_GO_SYNC: 0.11}


@dataclass(frozen=True)
class Limits:
    pool_rps: float
    process_rps: float
    host_rps: float
    pool_vertex: int
    process_vertex: int

    @property
    def binding(self) -> str:
        limits = {"pool": self.pool_rps, "process": self.process_rps, "host": self.host_rps}
        return min(limits, key=limits.get)

    @property
    def capacity_rps(self) -> float:
        return min(self.pool_rps, self.process_rps, self.host_rps)


def process_cores(runtime: str) -> float:
    return float(min(DEFAULT_POOL_SIZE, HOST_CORES)) if runtime == RUNTIME_GO_SYNC else 1.0


def capacity_limits(graph: nx.DiGraph, runtime: str, burn_fraction: float) -> Limits:
    visits, holds = visits_and_holds(graph)
    cpu_ms = burn_fraction * DEFAULT_SERVICE_MEAN_MS + RUNTIME_COST_MS[runtime]
    pool: Dict[int, float] = {v: DEFAULT_POOL_SIZE * MS_PER_S / (visits[v] * holds[v]) for v in graph.nodes()}
    proc: Dict[int, float] = {v: process_cores(runtime) * MS_PER_S / (visits[v] * cpu_ms) for v in graph.nodes()}
    host = USABLE_CORE_SHARE * HOST_CORES * MS_PER_S / (sum(visits.values()) * cpu_ms)
    pool_vertex = min(pool, key=pool.get)
    proc_vertex = min(proc, key=proc.get)
    return Limits(pool[pool_vertex], proc[proc_vertex], host, pool_vertex, proc_vertex)


def crossover_burn_fraction(graph: nx.DiGraph, vertex: int, runtime: str) -> float:
    """Busy fraction at which vertex's process limit falls to its pool limit."""
    _, holds = visits_and_holds(graph)
    k = process_cores(runtime)
    return (k * holds[vertex] / DEFAULT_POOL_SIZE - RUNTIME_COST_MS[runtime]) / DEFAULT_SERVICE_MEAN_MS
